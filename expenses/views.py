import csv
import io
from datetime import datetime
from decimal import Decimal, InvalidOperation

from django.db import transaction
from django.db.models import Sum, Count
from django.db.models.functions import TruncMonth
from django.http import HttpResponse
from rest_framework import viewsets, permissions, status
from rest_framework.decorators import action
from rest_framework.parsers import MultiPartParser, FormParser, JSONParser
from rest_framework.response import Response

from .models import Category, Expense
from .serializers import CategorySerializer, ExpenseSerializer
from .services.categorizer import auto_assign_category
from .tasks import check_monthly_budget_alert


class CategoryViewSet(viewsets.ModelViewSet):
    serializer_class = CategorySerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return Category.objects.filter(user=self.request.user)

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)


class ExpenseViewSet(viewsets.ModelViewSet):
    serializer_class = ExpenseSerializer
    permission_classes = [permissions.IsAuthenticated]
    parser_classes = [JSONParser, MultiPartParser, FormParser]

    def get_queryset(self):
        # select_related avoids N+1 queries when fetching category_name
        return (
            Expense.objects.filter(user=self.request.user)
            .select_related('category')
        )

    def perform_create(self, serializer):
        category = serializer.validated_data.get('category')
        description = serializer.validated_data.get('description', '')

        # If the user didn't pick a category, run the rule-based categorizer
        if category is None:
            category = auto_assign_category(self.request.user, description)

        serializer.save(user=self.request.user, category=category)
        user_id = self.request.user.id
        transaction.on_commit(lambda: check_monthly_budget_alert.delay(user_id))

    @action(detail=False, methods=['get'], url_path='analytics/monthly')
    def monthly_analytics(self, request):
        summary = (
            Expense.objects.filter(user=request.user)
            .annotate(month=TruncMonth('date'))
            .values('month')
            .annotate(total_spent=Sum('amount'), count=Count('id'))
            .order_by('-month')
        )
        return Response(summary)

    @action(detail=False, methods=['get'], url_path='analytics/category')
    def category_analytics(self, request):
        summary = (
            Expense.objects.filter(user=request.user)
            .values('category__name')
            .annotate(total_spent=Sum('amount'), count=Count('id'))
            .order_by('-total_spent')
        )
        return Response(summary)

    @action(detail=False, methods=['post'], url_path='upload-csv')
    def upload_csv(self, request):
        file_obj = request.FILES.get('file')
        if not file_obj:
            return Response(
                {'error': 'No file provided. Upload a CSV under the "file" field.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if not file_obj.name.endswith('.csv'):
            return Response(
                {'error': 'Invalid file type. Please upload a .csv file.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            decoded_file = file_obj.read().decode('utf-8-sig')
        except UnicodeDecodeError:
            return Response(
                {'error': 'File must be UTF-8 encoded.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        reader = csv.DictReader(io.StringIO(decoded_file))
        required_columns = {'date', 'description', 'amount'}
        if not reader.fieldnames or not required_columns.issubset(
            {col.strip().lower() for col in reader.fieldnames}
        ):
            return Response(
                {'error': 'CSV must contain columns: date, description, amount (optional: category).'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        # Cache existing categories in memory to avoid repeated DB queries
        category_cache = {
            c.name.lower(): c for c in Category.objects.filter(user=request.user)
        }

        expenses_to_create = []
        errors = []

        for row_num, raw_row in enumerate(reader, start=2):
            row = {k.strip().lower(): (v.strip() if v else '') for k, v in raw_row.items()}

            description = row.get('description', '')
            if not description:
                errors.append(f"Row {row_num}: missing description.")
                continue

            try:
                amount = Decimal(row['amount'])
            except (InvalidOperation, KeyError):
                errors.append(f"Row {row_num}: invalid amount '{row.get('amount')}'.")
                continue

            try:
                date_val = datetime.strptime(row['date'], '%Y-%m-%d').date()
            except (ValueError, KeyError):
                errors.append(f"Row {row_num}: invalid date '{row.get('date')}' (use YYYY-MM-DD).")
                continue

            raw_cat = row.get('category', '')
            category = None
            if raw_cat:
                cat_key = raw_cat.lower()
                if cat_key in category_cache:
                    category = category_cache[cat_key]
                else:
                    category = Category.objects.create(user=request.user, name=raw_cat)
                    category_cache[cat_key] = category
            else:
                category = auto_assign_category(request.user, description)
                if category:
                    category_cache[category.name.lower()] = category

            expenses_to_create.append(
                Expense(
                    user=request.user,
                    category=category,
                    description=description,
                    amount=amount,
                    date=date_val,
                )
            )

        if expenses_to_create:
            Expense.objects.bulk_create(expenses_to_create)
            user_id = request.user.id
            transaction.on_commit(lambda: check_monthly_budget_alert.delay(user_id))

        return Response(
            {
                'created_count': len(expenses_to_create),
                'skipped_count': len(errors),
                'errors': errors,
            },
            status=status.HTTP_201_CREATED if expenses_to_create else status.HTTP_400_BAD_REQUEST,
        )

    @action(detail=False, methods=['get'], url_path='export-csv')
    def export_csv(self, request):
        response = HttpResponse(content_type='text/csv')
        response['Content-Disposition'] = 'attachment; filename="expenses_export.csv"'

        writer = csv.writer(response)
        writer.writerow(['date', 'description', 'category', 'amount'])

        for expense in self.get_queryset():
            writer.writerow([
                expense.date.isoformat(),
                expense.description,
                expense.category.name if expense.category else 'Uncategorized',
                str(expense.amount),
            ])

        return response
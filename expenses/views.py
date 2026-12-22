from django.db.models import Sum, Count
from django.db.models.functions import TruncMonth
from rest_framework import viewsets, permissions
from rest_framework.decorators import action
from rest_framework.response import Response
from .models import Category, Expense
from .serializers import CategorySerializer, ExpenseSerializer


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

    def get_queryset(self):
        # select_related avoids N+1 queries when fetching category_name
        return (
            Expense.objects.filter(user=self.request.user)
            .select_related('category')
        )

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)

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
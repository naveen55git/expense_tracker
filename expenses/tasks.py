from decimal import Decimal
from celery import shared_task
from django.contrib.auth import get_user_model
from django.core.mail import send_mail
from django.db.models import Sum
from django.utils import timezone
from .models import Expense

User = get_user_model()


@shared_task
def check_monthly_budget_alert(user_id):
    """
    Calculates a user's current month spending and triggers an alert
    email if they reach >= 80% or exceed 100% of their monthly budget.
    """
    try:
        user = User.objects.get(id=user_id)
    except User.DoesNotExist:
        return f"User {user_id} not found."

    budget = user.monthly_budget or Decimal('0.00')
    if budget <= 0:
        return f"No budget set for {user.email}."

    today = timezone.now().date()
    total_spent = (
        Expense.objects.filter(
            user=user,
            date__year=today.year,
            date__month=today.month,
        )
        .aggregate(total=Sum('amount'))['total']
        or Decimal('0.00')
    )

    percent_used = (total_spent / budget) * 100

    if percent_used >= 100:
        subject = "Budget Exceeded Alert - Expense Tracker"
        status_label = "EXCEEDED"
    elif percent_used >= 80:
        subject = "Budget Warning (80%+) - Expense Tracker"
        status_label = "WARNING"
    else:
        return f"OK: {user.email} is at {percent_used:.1f}% of budget."

    message = (
        f"Hi {user.full_name or user.email},\n\n"
        f"Status: {status_label}\n"
        f"Month: {today.strftime('%B %Y')}\n"
        f"Total Spent: {total_spent:.2f}\n"
        f"Monthly Budget: {budget:.2f}\n"
        f"Usage: {percent_used:.1f}%\n\n"
        f"Please review your expenses on your dashboard."
    )

    send_mail(
        subject=subject,
        message=message,
        from_email=None,  # Uses DEFAULT_FROM_EMAIL
        recipient_list=[user.email],
        fail_silently=False,
    )

    return f"Alert ({status_label}) sent to {user.email} ({percent_used:.1f}%)."
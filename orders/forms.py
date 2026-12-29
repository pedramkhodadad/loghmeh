from django import forms


class CheckoutForm(forms.Form):
    """فرم تسویه حساب: آدرس تحویل (اجباری) و کد تخفیف (اختیاری)."""

    delivery_address = forms.CharField(
        label="آدرس تحویل",
        error_messages={"required": "لطفاً آدرس تحویل را وارد کنید."},
        widget=forms.Textarea(attrs={"rows": 4}),
    )

    discount_code = forms.CharField(
        label="کد تخفیف",
        required=False,
        max_length=50,
        error_messages={"max_length": "کد تخفیف نمی‌تواند بیشتر از ۵۰ کاراکتر باشد."},
    )


from django import forms
from .models import Restaurant
from .models import Food
import re
from django.core.exceptions import ValidationError
DIGITS_FA_AR_TO_EN = str.maketrans('۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩', '01234567890123456789')


class RestaurantForm(forms.ModelForm):

    class Meta:
        model = Restaurant

        fields = [
            'name',
            'description',
            'address',
            'phone',
            'image',
            'is_active'
        ]

        labels = {
            'name': 'نام رستوران',
            'description': 'توضیحات',
            'address': 'آدرس',
            'phone': 'شماره تماس',
            'image': 'تصویر رستوران',
            'is_active': 'رستوران فعال باشد (در لیست عمومی نمایش داده شود)',
        }

        widgets = {
            'description': forms.Textarea(
                attrs={'rows': 4}
            ),

            'address': forms.Textarea(
                attrs={'rows': 3}
            ),
        }

    def clean_phone(self):
        phone = self.cleaned_data['phone'].strip()
        phone = phone.translate(DIGITS_FA_AR_TO_EN)
        phone = phone.replace(' ', '').replace('-', '')
        if not re.fullmatch(r'(0[0-9]{10}|\+98[0-9]{10})', phone):
            raise ValidationError('شماره تماس معتبر نیست (مثال: 09123456789 یا 02112345678).')
        return phone



class FoodForm(forms.ModelForm):

    class Meta:
        model = Food

        fields = [
            'name',
            'description',
            'price',
            'image',
            'is_available',
            
        ]

        widgets = {
            'price': forms.NumberInput(attrs={'min': '1', 'step': '1'}),
        }

        labels = {
            'name': 'نام غذا',
            'description': 'توضیحات غذا',
            'price': 'قیمت',
            'image': 'تصویر غذا',
            'is_available': 'موجود بودن غذا',
        }

    def clean_price(self):
        price = self.cleaned_data['price']
        if price <= 0:
            raise ValidationError('قیمت باید بزرگ‌تر از صفر باشد.')
        return price

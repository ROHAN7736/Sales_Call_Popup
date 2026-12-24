from django import forms
from django.contrib.auth.forms import AuthenticationForm

from .models import Contact, clean_number


class StaffLoginForm(AuthenticationForm):
    def confirm_login_allowed(self, user):
        super().confirm_login_allowed(user)
        if not user.is_staff:
            raise forms.ValidationError("This account does not have staff access.", code="not_staff")


class ContactForm(forms.ModelForm):
    phone = forms.CharField(max_length=20, label="Phone")

    class Meta:
        model = Contact
        fields = ["name", "phone", "address", "interest", "stage", "source"]
        widgets = {"address": forms.Textarea(attrs={"rows": 2})}

    def clean_phone(self):
        phone = clean_number(self.cleaned_data["phone"])
        if len(phone) != 10:
            raise forms.ValidationError("Enter a 10 digit mobile number.")
        return phone

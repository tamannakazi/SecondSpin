from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.core.exceptions import ValidationError

from .models import Product, User


class RegisterForm(UserCreationForm):
    ROLE_CHOICES = [
        ("customer", "Customer (buy items)"),
        ("seller", "Seller (list items)"),
    ]
    role = forms.ChoiceField(choices=ROLE_CHOICES)
    email = forms.EmailField(required=True)

    class Meta:
        model = User
        fields = ["username", "email", "role", "password1", "password2"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["role"].widget.attrs.update({"class": "form-select"})
        for name in ["username", "email", "password1", "password2"]:
            self.fields[name].widget.attrs.update({"class": "form-control"})

    def clean_email(self):
        email = self.cleaned_data["email"]
        if User.objects.filter(email__iexact=email).exists():
            raise ValidationError("That email is already registered.")
        return email


class ProfileForm(forms.ModelForm):
    new_password = forms.CharField(
        required=False, widget=forms.PasswordInput, min_length=6,
        help_text="Leave blank to keep your current password.",
    )

    class Meta:
        model = User
        fields = ["email", "phone", "address"]
        widgets = {
            "address": forms.Textarea(attrs={"rows": 2, "class": "form-control"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for name in ["email", "phone"]:
            self.fields[name].widget.attrs.update({"class": "form-control"})
        self.fields["new_password"].widget.attrs.update({"class": "form-control"})


class ProductForm(forms.ModelForm):
    class Meta:
        model = Product
        fields = ["name", "description", "category", "condition", "price"]
        widgets = {
            "description": forms.Textarea(attrs={"rows": 3, "class": "form-control"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["name"].widget.attrs.update({"class": "form-control"})
        self.fields["category"].widget.attrs.update({"class": "form-select"})
        self.fields["condition"].widget.attrs.update({"class": "form-select"})
        self.fields["price"].widget.attrs.update({"class": "form-control"})

    def clean_price(self):
        price = self.cleaned_data["price"]
        if price <= 0:
            raise ValidationError("Price must be greater than zero.")
        return price


class MultiImageField(forms.FileField):
    """Allows a plain <input multiple> to validate as a list of files."""
    def clean(self, data, initial=None):
        return data


class ProductImagesForm(forms.Form):
    images = MultiImageField(
        required=False,
        widget=forms.ClearableFileInput(attrs={"multiple": True, "accept": "image/*"}),
    )

from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User
from django.db import transaction
from .models import Customer, ServiceRequest, Technician, Plan, Box

class CustomerForm(forms.ModelForm):
    name = forms.CharField(widget=forms.TextInput(attrs={
        'class': 'form-control',
        'placeholder': 'Enter customer name'
    }))
    house_number = forms.CharField(widget=forms.TextInput(attrs={
        'class': 'form-control',
        'placeholder': 'Enter house/flat number'
    }))
    floor = forms.CharField(required=False, widget=forms.TextInput(attrs={
        'class': 'form-control',
        'placeholder': 'Enter floor (optional)'
    }))
    block_number = forms.CharField(required=False, widget=forms.TextInput(attrs={
        'class': 'form-control',
        'placeholder': 'Enter block number (optional)'
    }))
    area = forms.CharField(widget=forms.TextInput(attrs={
        'class': 'form-control',
        'placeholder': 'Enter area/locality'
    }))
    city = forms.CharField(widget=forms.TextInput(attrs={
        'class': 'form-control',
        'placeholder': 'Enter city'
    }))
    pincode = forms.CharField(widget=forms.TextInput(attrs={
        'class': 'form-control',
        'placeholder': 'Enter pincode'
    }))
    contact = forms.CharField(widget=forms.TextInput(attrs={
        'class': 'form-control',
        'placeholder': 'Enter contact number'
    }))
    remarks = forms.CharField(required=False, widget=forms.Textarea(attrs={
        'class': 'form-control',
        'placeholder': 'Enter any additional remarks',
        'rows': 3
    }))

    class Meta:
        model = Customer
        fields = [
            'name', 'house_number', 'floor', 'block_number', 
            'area', 'city', 'pincode', 'contact', 'remarks'
        ]

    def clean_contact(self):
        contact = self.cleaned_data.get('contact')
        if contact:
            # Remove any spaces or special characters
            contact = ''.join(c for c in contact if c.isdigit())
            if len(contact) < 10:
                raise forms.ValidationError("Contact number must be at least 10 digits")
        return contact
    
    def clean_pincode(self):
        pincode = self.cleaned_data.get('pincode')
        if not pincode.isdigit():
            raise forms.ValidationError("Pincode should contain only digits")
        if len(pincode) != 6:
            raise forms.ValidationError("Pincode should be exactly 6 digits")
        return pincode

class SignUpForm(UserCreationForm):
    first_name = forms.CharField(max_length=30, required=True, widget=forms.TextInput(attrs={
        'class': 'form-control',
        'placeholder': 'Enter first name'
    }))
    last_name = forms.CharField(max_length=30, required=True, widget=forms.TextInput(attrs={
        'class': 'form-control',
        'placeholder': 'Enter last name'
    }))
    email = forms.EmailField(max_length=254, required=True, widget=forms.EmailInput(attrs={
        'class': 'form-control',
        'placeholder': 'Enter email address'
    }))
    username = forms.CharField(max_length=150, required=True, widget=forms.TextInput(attrs={
        'class': 'form-control',
        'placeholder': 'Enter username'
    }))
    password1 = forms.CharField(widget=forms.PasswordInput(attrs={
        'class': 'form-control',
        'placeholder': 'Enter password'
    }))
    password2 = forms.CharField(widget=forms.PasswordInput(attrs={
        'class': 'form-control',
        'placeholder': 'Confirm password'
    }))

    class Meta:
        model = User
        fields = ('username', 'first_name', 'last_name', 'email', 'password1', 'password2')

class CustomerForm(forms.ModelForm):
    contact = forms.CharField(
        label='Phone Number',
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': 'Enter 10-digit phone number',
            'pattern': '[0-9]{10}',
            'required': True
        })
    )
    
    def clean_contact(self):
        contact = self.cleaned_data.get('contact')
        if not contact:
            raise forms.ValidationError("Phone number is required")
        if not contact.isdigit():
            raise forms.ValidationError("Phone number must contain only digits")
        if len(contact) != 10:
            raise forms.ValidationError("Phone number must be 10 digits long")
        
        # Check if phone number is already in use
        if Customer.objects.filter(contact=contact).exclude(id=self.instance.id if self.instance else None).exists():
            raise forms.ValidationError("This phone number is already registered")
            
        return contact

    def clean(self):
        cleaned_data = super().clean()
        # Required fields validation with descriptive messages
        required_fields = {
            'name': 'Customer name is required',
            'house_number': 'House/Flat number is required',
            'area': 'Area/Society name is required',
            'city': 'City is required',
            'pincode': 'PIN code is required'
        }
        
        errors = {}
        for field, message in required_fields.items():
            value = cleaned_data.get(field, '').strip()
            if not value:
                errors[field] = message
        
        # PIN code validation
        pincode = cleaned_data.get('pincode', '')
        if pincode:
            if not pincode.isdigit():
                errors['pincode'] = 'PIN code must contain only digits'
            elif len(pincode) != 6:
                errors['pincode'] = 'PIN code must be 6 digits long'
                
        if errors:
            raise forms.ValidationError(errors)
            
        return cleaned_data

    @transaction.atomic
    def save(self, commit=True):
        customer = super().save(commit=False)
        try:
            if not customer.customer_id:
                # Use select_for_update to prevent race conditions
                last_customer = Customer.objects.select_for_update().order_by('-customer_id').first()
                if last_customer and last_customer.customer_id and last_customer.customer_id.startswith('CUS'):
                    next_num = int(last_customer.customer_id[3:]) + 1
                else:
                    next_num = 1
                customer.customer_id = f'CUS{next_num:06d}'

            if not customer.id:  # New customer
                customer.status = 'new'
            
            if commit:
                customer.save()
            return customer
                
        except Exception as e:
            raise forms.ValidationError(f"Error creating customer: {str(e)}")
        
    class Meta:
        model = Customer
        fields = ['name', 'contact', 'house_number', 'floor', 'block_number', 
                 'area', 'city', 'pincode', 'remarks']
        widgets = {
            'name': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Customer Name',
                'required': True
            }),
            'house_number': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'House/Flat Number',
                'required': True
            }),
            'floor': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Floor Number'
            }),
            'block_number': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Block/Wing Number'
            }),
            'area': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Area/Society Name'
            }),
            'city': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'City'
            }),
            'pincode': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'PIN Code'
            }),
            'remarks': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 3,
                'placeholder': 'Any additional notes or remarks'
            }),
        }

class BoxForm(forms.ModelForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Add help text for status field
        self.fields['status'].help_text = (
            'Available: Box is ready to be assigned. '
            'Faulty: Box needs repair. '
            'Retired: Box is no longer in service.'
        )
        # Make box_number uppercase
        if 'box_number' in self.data:
            self.data = self.data.copy()
            self.data['box_number'] = self.data['box_number'].upper()
            
        # Limit status choices based on current state
        if self.instance and self.instance.pk:
            choices = []
            if self.instance.status == 'assigned':
                choices = [('assigned', 'Assigned')]  # Can't change status while assigned
            elif self.instance.status == 'faulty':
                choices = [('faulty', 'Faulty'), ('available', 'Available')]  # Can repair
            elif self.instance.status == 'retired':
                choices = [('retired', 'Retired')]  # Can't unretire
            else:  # available
                choices = [('available', 'Available'), ('faulty', 'Faulty'), ('retired', 'Retired')]
            self.fields['status'].choices = choices
    
    def clean_box_number(self):
        box_number = self.cleaned_data['box_number'].upper()
        # Check if box number exists, excluding current instance
        if Box.objects.filter(box_number=box_number).exclude(pk=self.instance.pk if self.instance else None).exists():
            raise forms.ValidationError('A box with this number already exists.')
        return box_number
    
    class Meta:
        model = Box
        fields = ['box_number', 'box_type', 'status', 'remarks']
        widgets = {
            'remarks': forms.Textarea(attrs={'rows': 3}),
            'box_number': forms.TextInput(attrs={'placeholder': 'e.g., BOX001'}),
        }

class BoxAssignmentForm(forms.Form):
    box = forms.ModelChoiceField(
        queryset=Box.objects.filter(status='available'),
        empty_label=None,
        label='Available Boxes',
        help_text='Select an available box to assign to this customer.'
    )
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['box'].label_from_instance = lambda obj: f"{obj.box_number} ({obj.box_type.name})"

class BoxRechargeForm(forms.Form):
    plan = forms.ModelChoiceField(
        queryset=Plan.objects.none(),
        empty_label=None,
        widget=forms.Select(attrs={
            'class': 'form-select',
            'required': True
        })
    )
    months = forms.IntegerField(
        min_value=1,
        initial=1,
        widget=forms.NumberInput(attrs={
            'class': 'form-control',
            'required': True,
            'min': '1'
        })
    )
    payment_method = forms.ChoiceField(
        choices=[
            ('cash', 'Cash'),
            ('upi', 'UPI/Online'),
            ('card', 'Card'),
        ],
        widget=forms.Select(attrs={
            'class': 'form-select',
            'required': True
        })
    )
    transaction_id = forms.CharField(
        required=False,
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': 'Enter transaction ID (optional)'
        })
    )
    remarks = forms.CharField(
        required=False,
        widget=forms.Textarea(attrs={
            'class': 'form-control',
            'rows': '3',
            'placeholder': 'Add any additional notes'
        })
    )
    
    def __init__(self, *args, box=None, **kwargs):
        super().__init__(*args, **kwargs)
        if box:
            # Only show plans compatible with this box type
            self.fields['plan'].queryset = Plan.objects.filter(box_type=box.box_type)
            # Add plan prices to choices for JavaScript
            self.fields['plan'].choices = [
                (plan.id, f"{plan} - ₹{plan.price}") for plan in self.fields['plan'].queryset
            ]

class ServiceRequestForm(forms.ModelForm):
    class Meta:
        model = ServiceRequest
        fields = [
            'request_type', 'priority', 'description',
            'customer', 'technician', 'status', 
            'new_connection_name', 'new_connection_phone', 'new_connection_email', 
            'new_connection_address', 'preferred_plan', 'complaint_category', 
            'issue_start_date', 'issue_frequency', 'affected_channels', 
            'attempted_solutions', 'resolution_notes'
        ]
        widgets = {
            'request_type': forms.HiddenInput(),
            'description': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 3,
                'placeholder': 'Please describe your request in detail'
            }),
            'customer': forms.Select(attrs={'class': 'form-select'}),
            'new_connection_name': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Enter full name'
            }),
            'new_connection_phone': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Enter contact number'
            }),
            'new_connection_email': forms.EmailInput(attrs={
                'class': 'form-control',
                'placeholder': 'Enter email address'
            }),
            'new_connection_address': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 3,
                'placeholder': 'Enter complete installation address'
            }),
            'preferred_plan': forms.Select(attrs={'class': 'form-select'}),
            'complaint_category': forms.Select(attrs={'class': 'form-select'}),
            'issue_start_date': forms.DateInput(attrs={
                'class': 'form-control',
                'type': 'date'
            }),
            'issue_frequency': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'How often does the issue occur?'
            }),
            'affected_channels': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 2,
                'placeholder': 'List any specific channels affected'
            }),
            'attempted_solutions': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 2,
                'placeholder': 'What solutions have you tried?'
            }),
            'priority': forms.Select(attrs={'class': 'form-select'}),
            'technician': forms.Select(attrs={'class': 'form-select'}),
            'status': forms.Select(attrs={'class': 'form-select'}),
            'resolution_notes': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 3,
                'placeholder': 'Enter resolution details or notes'
            })
        }
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Make fields optional at first
        for field in self.fields:
            self.fields[field].required = False
        
        # Set required fields based on request type
        if self.instance.pk:  # Existing record
            if self.instance.request_type == 'new_connection':
                required_fields = ['new_connection_name', 'new_connection_phone', 'new_connection_address']
            elif self.instance.request_type == 'complaint':
                required_fields = ['customer', 'complaint_category', 'description']
            else:
                required_fields = ['customer', 'description']
                
            for field in required_fields:
                self.fields[field].required = True

    class Meta:
        model = ServiceRequest
        fields = [
            'request_type', 'priority', 'description',
            'customer', 'technician', 'status', 
            'new_connection_name', 'new_connection_phone', 'new_connection_email', 
            'new_connection_address', 'preferred_plan', 'complaint_category', 
            'issue_start_date', 'issue_frequency', 'affected_channels', 
            'attempted_solutions', 'resolution_notes'
        ]
        widgets = {
            'request_type': forms.HiddenInput(),
            'description': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 3,
                'placeholder': 'Please describe your request in detail'
            }),
            'customer': forms.Select(attrs={'class': 'form-select'}),
            'technician': forms.Select(attrs={'class': 'form-select'}),
            'status': forms.Select(attrs={'class': 'form-select'}),
            'priority': forms.Select(attrs={'class': 'form-select'})
        }

    def clean(self):
        cleaned_data = super().clean()
        if not cleaned_data.get('status'):
            cleaned_data['status'] = 'open'
        return cleaned_data

class PlanForm(forms.ModelForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['name'].widget.attrs.update({
            'class': 'form-control',
            'placeholder': 'Enter plan name',
            'pattern': '.{3,}',
            'title': 'Plan name must be at least 3 characters long'
        })
        self.fields['box_type'].widget.attrs.update({
            'class': 'form-select'
        })
        self.fields['speed'].widget.attrs.update({
            'class': 'form-control',
            'placeholder': 'Enter speed in Mbps'
        })
        self.fields['price'].widget.attrs.update({
            'class': 'form-control',
            'min': '0',
            'step': '0.01',
            'placeholder': 'Enter monthly price'
        })
        self.fields['validity_days'].widget.attrs.update({
            'class': 'form-control',
            'min': '1',
            'placeholder': 'Enter validity in days'
        })

    def clean_name(self):
        name = self.cleaned_data.get('name')
        if len(name) < 3:
            raise forms.ValidationError("Plan name must be at least 3 characters long")
        return name

    def clean_price(self):
        price = self.cleaned_data.get('price')
        if price is not None and price <= 0:
            raise forms.ValidationError("Price must be greater than 0")
        return price

    def clean_speed(self):
        speed = self.cleaned_data.get('speed')
        try:
            # Remove 'Mbps' or similar text and any spaces
            speed_str = ''.join(c for c in speed if c.isdigit() or c == '.')
            speed_value = float(speed_str)
            if speed_value <= 0:
                raise forms.ValidationError("Speed must be greater than 0")
            return f"{speed_value} Mbps"
        except (ValueError, AttributeError):
            raise forms.ValidationError("Please enter a valid speed value (e.g., '100' or '100 Mbps')")

    def clean_validity_days(self):
        days = self.cleaned_data.get('validity_days')
        if days is not None and days <= 0:
            raise forms.ValidationError("Validity must be at least 1 day")
        return days

    class Meta:
        model = Plan
        fields = ['name', 'box_type', 'speed', 'price', 'validity_days']
        help_texts = {
            'name': 'A unique name for the plan (e.g. "Basic HD", "Premium 4K")',
            'box_type': 'The type of box this plan is compatible with',
            'speed': 'Internet speed in Mbps',
            'price': 'Monthly subscription price',
            'validity_days': 'Number of days the plan is valid for'
        }

class TechnicianForm(forms.ModelForm):
    class Meta:
        model = Technician
        fields = ['name', 'phone', 'area', 'remarks']
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control'}),
            'phone': forms.TextInput(attrs={'class': 'form-control'}),
            'area': forms.TextInput(attrs={'class': 'form-control'}),
            'remarks': forms.Textarea(attrs={'class': 'form-control', 'rows': 3})
        }
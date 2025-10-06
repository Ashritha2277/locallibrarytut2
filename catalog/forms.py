from django import forms
from .models import BookInstance


class LoanBookForm(forms.ModelForm):
    """Form for a librarian to loan books."""
    # Display-only field for the book title
    book_title = forms.CharField(disabled=True, required=False, label="Book Title")

    class Meta:
        model = BookInstance
        # Only show the display title and the borrower picker
        fields = ('book_title', 'borrower')

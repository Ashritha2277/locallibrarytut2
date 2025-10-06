# catalog/views.py
from django.http import HttpResponseRedirect
from django.urls import reverse
from django.shortcuts import render, get_object_or_404, redirect
from django.views import generic
from django.views.generic.edit import CreateView, UpdateView
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.contrib import messages
from .models import Book, Author, BookInstance, Genre
from .forms import LoanBookForm
import datetime


# -----------------------
#        INDEX VIEW
# -----------------------
def index(request):
    """View function for home page of site."""
    num_books = Book.objects.count()
    num_instances = BookInstance.objects.count()
    num_instances_available = BookInstance.objects.filter(status__exact='a').count()
    num_authors = Author.objects.count()

    num_visits = request.session.get('num_visits', 0)
    request.session['num_visits'] = num_visits + 1

    context = {
        'num_books': num_books,
        'num_instances': num_instances,
        'num_instances_available': num_instances_available,
        'num_authors': num_authors,
        'num_visits': num_visits,
    }
    return render(request, 'catalog/index.html', context=context)


# -----------------------
#        BOOK VIEWS
# -----------------------
class BookListView(LoginRequiredMixin, generic.ListView):
    model = Book
    template_name = 'catalog/book_list.html'
    context_object_name = 'book_list'


class BookDetailView(LoginRequiredMixin, generic.DetailView):
    model = Book
    template_name = 'catalog/book_detail.html'


# -----------------------
#   BOOK CRUD (Admin only)
# -----------------------
class BookCreate(LoginRequiredMixin, UserPassesTestMixin, CreateView):
    """Create a new Book (superusers only)."""
    model = Book
    fields = ['title', 'author', 'summary', 'isbn', 'genre', 'book_image']

    def test_func(self):
        return self.request.user.is_superuser

    def form_valid(self, form):
        post = form.save(commit=False)
        post.save()

        # for all genres selected - add the genre many-to-many record
        for genre in form.cleaned_data.get('genre', []):
            # support either Genre instance or a name
            the_genre = get_object_or_404(Genre, name=getattr(genre, 'name', genre))
            post.genre.add(the_genre)

        post.save()
        messages.success(self.request, f'Book “{post.title}” created.')
        return HttpResponseRedirect(reverse('book_list'))


class BookUpdate(LoginRequiredMixin, UserPassesTestMixin, UpdateView):
    """Update a Book (superusers only)."""
    model = Book
    fields = ['title', 'author', 'summary', 'isbn', 'genre', 'book_image']

    def test_func(self):
        return self.request.user.is_superuser

    def form_valid(self, form):
        post = form.save(commit=False)

        # delete the previously stored genres for the book
        post.genre.clear()

        # for all genres selected - add the genre many-to-many record
        for genre in form.cleaned_data.get('genre', []):
            the_genre = get_object_or_404(Genre, name=getattr(genre, 'name', genre))
            post.genre.add(the_genre)

        post.save()
        messages.success(self.request, f'Book “{post.title}” updated.')
        return HttpResponseRedirect(reverse('book_list'))


def book_delete(request, pk):
    """Delete a Book only if it has no copies (superusers only)."""
    if not (request.user.is_authenticated and request.user.is_superuser):
        messages.error(request, "You are not authorized to delete books.")
        return redirect('book_list')

    book = get_object_or_404(Book, pk=pk)

    if BookInstance.objects.filter(book=book).exists():
        messages.error(request, f'“{book.title}” cannot be deleted because copies exist.')
    else:
        book.delete()
        messages.success(request, f'Book “{book.title}” deleted.')

    return redirect('book_list')


# -----------------------
#       AUTHOR VIEWS
# -----------------------
class AuthorListView(LoginRequiredMixin, generic.ListView):
    model = Author
    template_name = 'catalog/author_list.html'
    context_object_name = 'author_list'
    ordering = ['last_name', 'first_name']


class AuthorDetailView(LoginRequiredMixin, generic.DetailView):
    model = Author
    template_name = 'catalog/author_detail.html'


class AuthorCreate(CreateView):
    """Create a new author, including optional image."""
    model = Author
    fields = ['first_name', 'last_name', 'date_of_birth', 'date_of_death', 'author_image']

    def form_valid(self, form):
        post = form.save(commit=False)
        post.save()
        return HttpResponseRedirect(reverse('author_list'))


class AuthorUpdate(UpdateView):
    """Update author details, including image."""
    model = Author
    fields = ['first_name', 'last_name', 'date_of_birth', 'date_of_death', 'author_image']

    def form_valid(self, form):
        post = form.save(commit=False)
        post.save()
        return HttpResponseRedirect(reverse('author_list'))


# -----------------------
#   AUTHOR DELETE VIEW
# -----------------------
def author_delete(request, pk):
    """Delete an author only if they have no books."""
    author = get_object_or_404(Author, pk=pk)

    if Book.objects.filter(author=author).exists():
        messages.error(request, f"Author '{author}' cannot be deleted because they have existing books.")
    else:
        author.delete()
        messages.success(request, f"Author '{author}' was deleted successfully.")

    return redirect('author_list')


# -----------------------
#   USER’S LOANED BOOKS
# -----------------------
class LoanedBooksByUserListView(LoginRequiredMixin, generic.ListView):
    """Generic class-based view listing books on loan to the current user."""
    model = BookInstance
    template_name = 'catalog/my_books.html'
    paginate_by = 10

    def get_queryset(self):
        return (
            BookInstance.objects
            .filter(borrower=self.request.user)
            .filter(status__exact='o')
            .order_by('due_back')
        )


# -----------------------
#   AVAILABLE BOOKS LIST
# -----------------------
class AvailBooksListView(generic.ListView):
    """Generic class-based view listing all available books (status = 'a')."""
    model = BookInstance
    template_name = 'catalog/bookinstance_list_available.html'
    paginate_by = 10

    def get_queryset(self):
        return BookInstance.objects.filter(status__exact='a').order_by('book__title')


# -----------------------
#   LOAN BOOK (LIBRARIAN)
# -----------------------
def loan_book_librarian(request, pk):
    """View function for loaning a specific BookInstance by a librarian."""
    book_instance = get_object_or_404(BookInstance, pk=pk)

    if request.method == 'POST':
        form = LoanBookForm(request.POST, instance=book_instance)
        if form.is_valid():
            book_instance = form.save()
            book_instance.due_back = datetime.date.today() + datetime.timedelta(weeks=4)
            book_instance.status = 'o'  # On loan
            book_instance.save()
            return HttpResponseRedirect(reverse('all_available'))
    else:
        form = LoanBookForm(instance=book_instance, initial={'book_title': book_instance.book.title})

    return render(request, 'catalog/loan_book_librarian.html', {'form': form})

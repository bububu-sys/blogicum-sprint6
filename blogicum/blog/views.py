from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Count
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_http_methods, require_POST

from .forms import CommentForm, PostForm, ProfileForm, RegistrationForm
from .models import Category, Comment, Post

PAGE_SIZE = 10


def posts_with_details():
    return Post.objects.select_related(
        'author', 'category', 'location'
    ).annotate(comment_count=Count('comments')).order_by('-pub_date', '-pk')


def published_posts():
    return posts_with_details().filter(
        is_published=True, category__is_published=True,
        pub_date__lte=timezone.now(),
    )


def visible_post(request, post_id):
    own_posts = posts_with_details().filter(author=request.user.pk)
    posts = published_posts() | own_posts
    return get_object_or_404(posts, pk=post_id)


def paginated_posts(request, posts):
    page = Paginator(posts, PAGE_SIZE).get_page(request.GET.get('page'))
    return {'post_list': page.object_list, 'page_obj': page}


def index(request):
    return render(request, 'blog/index.html',
                  paginated_posts(request, published_posts()))


def category_posts(request, category_slug):
    category = get_object_or_404(
        Category, slug=category_slug, is_published=True
    )
    context = paginated_posts(
        request, published_posts().filter(category=category)
    )
    return render(request, 'blog/category.html', {**context, 'category': category})


def profile(request, username):
    author = get_object_or_404(get_user_model(), username=username)
    posts = posts_with_details() if author == request.user else published_posts()
    context = paginated_posts(request, posts.filter(author=author))
    return render(request, 'blog/profile.html', {**context, 'profile': author})


@require_http_methods(['GET', 'POST'])
def register(request):
    if request.user.is_authenticated:
        return redirect('blog:profile', username=request.user.username)
    form = RegistrationForm(request.POST if request.method == 'POST' else None)
    if form.is_valid():
        form.save()
        return redirect('login')
    return render(request, 'registration/registration_form.html', {'form': form})


@login_required
@require_http_methods(['GET', 'POST'])
def edit_profile(request):
    form = ProfileForm(
        request.POST if request.method == 'POST' else None, instance=request.user
    )
    if form.is_valid():
        user = form.save()
        return redirect('blog:profile', username=user.username)
    return render(request, 'blog/user.html', {'form': form})


def render_post(request, post, form):
    return render(request, 'blog/detail.html', {
        'post': post, 'form': form,
        'comments': post.comments.select_related('author'),
    })


def post_detail(request, id):
    return render_post(request, visible_post(request, id), CommentForm())


@login_required
@require_http_methods(['GET', 'POST'])
def create_post(request):
    if request.method == 'POST':
        form = PostForm(request.POST, request.FILES)
        if form.is_valid():
            post = form.save(commit=False)
            post.author = request.user
            post.save()
            return redirect('blog:profile', username=request.user.username)
    else:
        form = PostForm(initial={'pub_date': timezone.localtime()})
    return render(request, 'blog/create.html', {'form': form})


@login_required
@require_http_methods(['GET', 'POST'])
def edit_post(request, post_id):
    post = visible_post(request, post_id)
    if request.user != post.author:
        return redirect('blog:post_detail', id=post.id)
    if request.method == 'POST':
        form = PostForm(request.POST, request.FILES, instance=post)
        if form.is_valid():
            form.save()
            return redirect('blog:post_detail', id=post.id)
    else:
        form = PostForm(instance=post)
    return render(request, 'blog/create.html', {'form': form, 'post': post})


@login_required
@require_http_methods(['GET', 'POST'])
def delete_post(request, post_id):
    post = visible_post(request, post_id)
    if request.user != post.author:
        return redirect('blog:post_detail', id=post.id)
    if request.method == 'POST':
        post.delete()
        return redirect('blog:profile', username=request.user.username)
    return render(request, 'blog/create.html', {'post': post, 'deleting': True})


@login_required
@require_POST
def add_comment(request, post_id):
    post = visible_post(request, post_id)
    form = CommentForm(request.POST)
    if form.is_valid():
        Comment.objects.create(
            post=post, author=request.user, text=form.cleaned_data['text']
        )
        return redirect('blog:post_detail', id=post.id)
    return render_post(request, post, form)


@login_required
@require_http_methods(['GET', 'POST'])
def edit_comment(request, post_id, comment_id):
    post = visible_post(request, post_id)
    comment = get_object_or_404(Comment, post=post, pk=comment_id)
    if request.user != comment.author:
        return redirect('blog:post_detail', id=post.id)
    form = CommentForm(
        request.POST if request.method == 'POST' else None, instance=comment
    )
    if form.is_valid():
        form.save()
        return redirect('blog:post_detail', id=post.id)
    return render(request, 'blog/comment.html', {'post': post, 'form': form})


@login_required
@require_http_methods(['GET', 'POST'])
def delete_comment(request, post_id, comment_id):
    post = visible_post(request, post_id)
    comment = get_object_or_404(Comment, post=post, pk=comment_id)
    if request.user != comment.author:
        return redirect('blog:post_detail', id=post.id)
    if request.method == 'POST':
        comment.delete()
        return redirect('blog:post_detail', id=post.id)
    return render(request, 'blog/comment.html', {
        'post': post, 'comment': comment, 'deleting': True,
    })

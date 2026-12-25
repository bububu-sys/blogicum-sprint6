from datetime import timedelta
from io import BytesIO
from pathlib import Path

import pytest
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client
from django.urls import reverse
from django.utils import timezone
from PIL import Image

from blog.models import Category, Comment, Post

pytestmark = pytest.mark.django_db
DEMO_PASSWORD = 'Test-User!S6-42'


def detail(post):
    return reverse('blog:post_detail', args=[post.pk])


def test_user_can_register_upload_post_and_manage_comments(client, settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path
    user_model = get_user_model()
    response = client.post(reverse('registration'), {
        'username': 'author', 'email': 'author@example.test',
        'password1': DEMO_PASSWORD, 'password2': DEMO_PASSWORD,
    })
    assert response.url == reverse('login')
    assert client.login(username='author', password=DEMO_PASSWORD)
    author = user_model.objects.get(username='author')
    category = Category.objects.create(title='Notes', slug='notes')
    image_bytes = BytesIO()
    Image.new('RGB', (8, 8)).save(image_bytes, 'PNG')
    response = client.post(reverse('blog:create_post'), {
        'title': 'First post', 'text': 'Post body', 'category': category.pk,
        'pub_date': timezone.now() - timedelta(minutes=1),
        'image': SimpleUploadedFile('sample.png', image_bytes.getvalue(), 'image/png'),
    })
    post = Post.objects.get()
    assert response.url == reverse('blog:profile', args=[author.username])
    assert post.author == author
    assert Path(post.image.path).is_file()
    assert post.image.url in client.get(detail(post)).content.decode()
    assert post.image.url in client.get(reverse('blog:index')).content.decode()
    edit_post = reverse('blog:edit_post', args=[post.pk])
    response = client.post(edit_post, {
        'title': 'Edited post', 'text': post.text, 'category': category.pk,
        'pub_date': post.pub_date,
    })
    assert response.url == detail(post)
    post.refresh_from_db()
    assert post.title == 'Edited post'

    add_comment = reverse('blog:add_comment', args=[post.pk])
    assert client.post(add_comment, {'text': 'First comment'}).url == detail(post)
    comment = Comment.objects.get(post=post)
    edit_comment = reverse('blog:edit_comment', args=[post.pk, comment.pk])
    client.post(edit_comment, {'text': 'Updated comment'})
    comment.refresh_from_db()
    assert comment.text == 'Updated comment'
    assert client.get(reverse('blog:index')).context['post_list'][0].comment_count == 1

    delete_comment = reverse('blog:delete_comment', args=[post.pk, comment.pk])
    delete_post = reverse('blog:delete_post', args=[post.pk])
    other = user_model.objects.create_user('other')
    client.force_login(other)
    for action in (edit_post, delete_post, edit_comment, delete_comment):
        assert client.post(action).url == detail(post)
    assert Comment.objects.filter(pk=comment.pk).exists()
    assert Post.objects.filter(pk=post.pk).exists()
    client.force_login(author)
    assert client.get(delete_comment).status_code == 200
    assert client.get(delete_post).status_code == 200
    assert Comment.objects.filter(pk=comment.pk).exists()
    client.post(delete_comment)
    client.post(delete_post)
    assert not Post.objects.filter(pk=post.pk).exists()


def test_visibility_pagination_and_csrf(client):
    author = get_user_model().objects.create_user('author')
    category = Category.objects.create(title='Notes', slug='notes')
    common = {'author': author, 'category': category, 'text': 'Post body'}
    now = timezone.now()
    for number in range(11):
        Post.objects.create(title=str(number), pub_date=now, **common)
    future = Post.objects.create(title='Future', pub_date=now + timedelta(days=1), **common)
    hidden = Post.objects.create(title='Hidden', pub_date=now, is_published=False, **common)
    profile = reverse('blog:profile', args=[author.username])
    for url in (reverse('blog:index'), profile, reverse('blog:category_posts', args=['notes'])):
        assert len(client.get(url).context['post_list']) == 10
        assert len(client.get(url, {'page': 2}).context['post_list']) == 1
    assert client.get(detail(future)).status_code == 404
    assert client.get(detail(hidden)).status_code == 404
    assert client.get(reverse('blog:create_post')).status_code == 302
    client.force_login(author)
    assert client.get(detail(future)).status_code == 200
    assert client.get(detail(hidden)).status_code == 200
    assert client.get(profile).context['page_obj'].paginator.count == 13

    csrf_client = Client(enforce_csrf_checks=True)
    response = csrf_client.post(reverse('registration'))
    assert response.status_code == 403
    assert 'pages/403csrf.html' in [template.name for template in response.templates]


def test_profile_and_password_reset_use_django_auth(client, settings, tmp_path):
    settings.EMAIL_BACKEND = 'django.core.mail.backends.filebased.EmailBackend'
    settings.EMAIL_FILE_PATH = tmp_path
    user = get_user_model().objects.create_user(
        username='author', email='author@example.test', password=DEMO_PASSWORD,
    )
    client.force_login(user)
    response = client.post(reverse('blog:edit_profile'), {
        'username': 'updated', 'email': user.email, 'first_name': 'Anna',
    })
    assert response.url == reverse('blog:profile', args=['updated'])
    response = client.post(reverse('password_change'), {
        'old_password': DEMO_PASSWORD,
        'new_password1': 'Changed-Password!2026',
        'new_password2': 'Changed-Password!2026',
    })
    assert response.url == reverse('password_change_done')
    client.post(reverse('logout'))
    assert client.login(username='updated', password='Changed-Password!2026')
    client.post(reverse('logout'))
    response = client.post(reverse('password_reset'), {'email': user.email})
    assert response.url == reverse('password_reset_done')
    assert 'reset/' in next(tmp_path.iterdir()).read_text(encoding='utf-8')


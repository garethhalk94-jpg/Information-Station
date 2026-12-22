"""Forms for creating and editing articles and newsletters."""

from django import forms

from .models import Article, Newsletter


class ArticleForm(forms.ModelForm):
    """Form for journalists to create or edit an article."""

    class Meta:
        model = Article
        fields = ["title", "content", "publisher"]

    def __init__(self, *args, user, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance.pk is None:
            self.instance.author = user

        author = self.instance.author
        self.fields["publisher"].queryset = author.publishers_written_for.all()
        self.fields["publisher"].empty_label = "Independent (no publisher)"


class NewsletterForm(forms.ModelForm):
    """Form for journalists and editors to create or edit a newsletter."""

    class Meta:
        model = Newsletter
        fields = ["title", "description", "articles"]
        widgets = {"articles": forms.CheckboxSelectMultiple}

    def __init__(self, *args, user, publisher=None, **kwargs):
        super().__init__(*args, **kwargs)

        if self.instance.pk is None:
            self.instance.author = user
            if user.is_editor:
                self.instance.publisher = user.editor_publisher

        articles = Article.objects.filter(approved=True)

        if self.instance.publisher_id:
            articles = articles.filter(publisher_id=self.instance.publisher_id)
        else:
            articles = articles.filter(author=self.instance.author)
        self.fields["articles"].queryset = articles

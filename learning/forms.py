from django import forms


class MessageForm(forms.Form):
    content = forms.CharField(
        label="설명",
        max_length=5000,
        widget=forms.Textarea(attrs={"rows": 3, "placeholder": "AI 학생에게 개념을 설명해 주세요."}),
    )

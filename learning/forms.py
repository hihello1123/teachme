from django import forms
from django.conf import settings
from django.contrib.auth.models import User

class MessageForm(forms.Form):
    content = forms.CharField(
        label="설명",
        max_length=5000,
        widget=forms.Textarea(attrs={"rows": 3, "placeholder": "AI 학생에게 개념을 설명해 주세요."}),
    )


class SignUpForm(forms.Form):
    email = forms.EmailField(label="이메일")
    password1 = forms.CharField(label="비밀번호", min_length=8, widget=forms.PasswordInput)
    password2 = forms.CharField(label="비밀번호 확인", widget=forms.PasswordInput)

    def clean_email(self):
        email = self.cleaned_data["email"].lower()
        if User.objects.filter(email=email).exists():
            raise forms.ValidationError("이미 가입된 이메일입니다.")
        return email

    def clean(self):
        cleaned = super().clean()
        if cleaned.get("password1") and cleaned.get("password2") and cleaned["password1"] != cleaned["password2"]:
            self.add_error("password2", "비밀번호가 일치하지 않습니다.")
        return cleaned


class LoginForm(forms.Form):
    email = forms.EmailField(label="이메일")
    password = forms.CharField(label="비밀번호", widget=forms.PasswordInput)


class ProjectForm(forms.Form):
    name = forms.CharField(label="프로젝트 이름", max_length=120, widget=forms.TextInput(attrs={"placeholder": "예: 운영체제 중간고사"}))
    description = forms.CharField(
        label="학습 목표",
        required=False,
        widget=forms.Textarea(attrs={"rows": 2, "placeholder": "이 프로젝트에서 준비할 시험 또는 학습 목표"}),
    )


class MultipleFileInput(forms.ClearableFileInput):
    allow_multiple_selected = True


class MultipleFileField(forms.FileField):
    widget = MultipleFileInput

    def clean(self, data, initial=None):
        files = data if isinstance(data, (list, tuple)) else [data]
        return [super(MultipleFileField, self).clean(file, initial) for file in files]


class UserMaterialForm(forms.Form):
    files = MultipleFileField(label="PDF 자료", widget=MultipleFileInput(attrs={"accept": ".pdf,application/pdf"}))

    def clean_files(self):
        files = self.cleaned_data["files"]
        if len(files) > settings.MAX_USER_MATERIAL_FILES_PER_UPLOAD:
            raise forms.ValidationError(f"한 번에 최대 {settings.MAX_USER_MATERIAL_FILES_PER_UPLOAD}개 PDF까지 업로드할 수 있습니다.")
        total_size = sum(file.size for file in files)
        if total_size > settings.MAX_USER_MATERIAL_TOTAL_UPLOAD_SIZE:
            raise forms.ValidationError("한 번의 업로드는 총 30MB 이하여야 합니다.")
        for file in files:
            if not file.name.lower().endswith(".pdf"):
                raise forms.ValidationError("PDF 파일만 업로드할 수 있습니다.")
            if file.size > settings.MAX_USER_MATERIAL_SIZE:
                raise forms.ValidationError("자료 크기는 15MB 이하여야 합니다.")
            if file.read(4) != b"%PDF":
                raise forms.ValidationError("올바른 PDF 파일이 아닙니다.")
            file.seek(0)
        return files

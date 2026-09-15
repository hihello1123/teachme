# TeachMe launchd 운영 안내

모든 TeachMe plist(`com.george.teachme.django.plist`, `com.george.teachme.ngrok.plist`, `com.george.teachme.ollama.plist`)는 `RunAtLoad`와 `KeepAlive`를 사용하지 않습니다. 따라서 로그인하거나 plist를 `bootstrap`하는 것만으로는 Django 서버, ngrok, Ollama가 시작 또는 재시작되지 않습니다.

로컬 Django 시연은 평소처럼 아래 명령으로 명시적으로 시작합니다.

```bash
uv run python manage.py runserver 127.0.0.1:8000
```

launchd로 Django 작업을 명시적으로 실행해야 할 때는 먼저 plist를 로드한 뒤 `kickstart`합니다.

```bash
launchctl bootstrap "gui/$(id -u)" "$PWD/ops/launchd/com.george.teachme.django.plist"
launchctl kickstart -k "gui/$(id -u)/com.george.teachme.django"
```

종료 및 등록 해제는 다음과 같습니다.

```bash
launchctl bootout "gui/$(id -u)/com.george.teachme.django"
```

PDF 업로드 인덱싱은 별도 작업자에서 처리합니다. 개발/시연 중에는 다음 명령을 별도 터미널에서 수동으로 실행합니다. 이 작업자는 현재 자동 실행하지 않습니다.

```bash
uv run python manage.py qcluster
```

`com.george.teachme.ngrok.plist`는 파일을 보존하지만 **intentionally disabled** 상태입니다. 애플리케이션 수준의 **authentication** 및 리소스 **ownership** 제어가 구현되기 전에는 로드하거나 실행하지 마십시오. 현재 TeachMe는 공개 URL을 제공하지 않습니다.

`com.george.teachme.ollama.plist`도 **수동 전용**입니다. Ollama가 필요한 경우에만 plist를 명시적으로 로드한 뒤 `launchctl kickstart`로 실행하거나, 개발 환경에서는 평소처럼 `ollama serve`를 직접 실행하십시오.

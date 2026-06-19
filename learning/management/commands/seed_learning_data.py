from django.core.management.base import BaseCommand

from learning.models import Subject, Topic


SEED_DATA = {
    "이산수학": ["명제논리", "집합", "관계", "그래프"],
    "Java": ["클래스와 객체", "상속", "인터페이스", "예외처리"],
    "한국사의 이해": [f"{number}강" for number in range(1, 16)],
}


class Command(BaseCommand):
    help = "TeachMe 초기 과목과 단원 데이터를 생성합니다."

    def handle(self, *args, **options):
        for subject_name, topic_names in SEED_DATA.items():
            subject, created = Subject.objects.get_or_create(name=subject_name)
            if created:
                self.stdout.write(f"과목 생성: {subject.name}")
            for topic_name in topic_names:
                _, topic_created = Topic.objects.get_or_create(subject=subject, name=topic_name)
                if topic_created:
                    self.stdout.write(f"  단원 생성: {topic_name}")
        self.stdout.write(self.style.SUCCESS("초기 학습 데이터 준비 완료"))

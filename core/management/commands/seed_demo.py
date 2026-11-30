"""python manage.py seed_demo

Fills the site with sample companies, jobs, candidates and applications, plus the two demo
logins shown on the login page. Run it once after the first deploy, and again whenever you
want to reset the demo (visitors may have edited things): it deletes ONLY the sample data
(every account on the reserved careernest.test domain) and creates it fresh.
"""
from datetime import datetime, time, timedelta

from django.conf import settings
from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand
from django.db import transaction
from django.urls import reverse
from django.utils import timezone

from accounts.models import Candidate, Company, User
from applications.models import Application
from core.demo import DEMO_CANDIDATE_EMAIL, DEMO_COMPANY_EMAIL, DEMO_DOMAIN
from jobs.models import Job
from notifications.models import Notification

# Phone numbers from the UK range reserved for fiction (+44 7700 900000-900999): never a real person
PHONE = '+44770090{:04d}'

COMPANIES = [
    # (email, username, display name, location, description, website)
    (DEMO_COMPANY_EMAIL, 'nimbus-labs', 'Nimbus Labs', 'Bengaluru, Karnataka',
     'Nimbus Labs builds cloud tools that help small teams ship faster. We are a product company '
     'of 60 engineers who care about clean code, code review and learning from each other.',
     'https://nimbus-labs.example.com'),
    (f'pixelcraft@{DEMO_DOMAIN}', 'pixelcraft-studio', 'PixelCraft Studio', 'Pune, Maharashtra',
     'A design-led studio building web and mobile apps for startups across India and Europe.',
     'https://pixelcraft.example.com'),
    (f'datawise@{DEMO_DOMAIN}', 'datawise-analytics', 'DataWise Analytics', 'Hyderabad, Telangana',
     'DataWise turns messy business data into dashboards and forecasts for retail and logistics companies.',
     'https://datawise.example.com'),
]

JOBS = [
    # (company index, title, category, type, location, min, max, experience, skills, description)
    (0, 'Backend Developer (Python/Django)', 'backend', 'full-time', 'Bengaluru (Hybrid)', 600000, 1000000,
     '0–2 years', 'Python, Django, PostgreSQL, Redis, Celery, REST APIs',
     'Build and run the APIs behind our products: new features, background jobs and database tuning.'),
    (0, 'Frontend Developer (React)', 'frontend', 'full-time', 'Bengaluru (Hybrid)', 500000, 900000,
     '0–2 years', 'JavaScript, React, TypeScript, Tailwind CSS',
     'Turn designs into fast, accessible screens and work closely with our backend team on the APIs.'),
    (0, 'DevOps Intern', 'devops', 'internship', 'Remote', 240000, 300000,
     'Students or fresh graduates', 'Linux, Docker, GitHub Actions, AWS',
     'Six-month internship: automate our deployments and learn how production systems are run.'),
    (1, 'UI/UX Designer', 'uiux', 'full-time', 'Pune', 450000, 800000,
     '1–3 years', 'Figma, Prototyping, User research, Design systems',
     'Design web and mobile apps from the first sketch to the finished, tested product.'),
    (1, 'Full Stack Developer', 'fullstack', 'contract', 'Remote', 700000, 1200000,
     '2–4 years', 'Django, React, PostgreSQL, Docker',
     'A six-month contract building a booking platform for a travel startup.'),
    (2, 'Data Analyst', 'data_science', 'full-time', 'Hyderabad', 500000, 850000,
     '0–2 years', 'SQL, Python, Pandas, Power BI',
     'Analyse sales and delivery data and present clear findings to our clients.'),
    (2, 'Machine Learning Engineer', 'data_science', 'full-time', 'Hyderabad (Hybrid)', 1200000, 2000000,
     '2–5 years', 'Python, scikit-learn, PyTorch, MLOps',
     'Build demand-forecasting models and take them from notebook to production.'),
]

CANDIDATES = [
    # (email, first, last, username, job title, location, level, skills)
    (DEMO_CANDIDATE_EMAIL, 'Aarav', 'Mehta', 'aarav-mehta', 'Python Developer', 'Bengaluru',
     'junior', 'Python, Django, PostgreSQL, Celery, Tailwind CSS, Git'),
    (f'diya.rao@{DEMO_DOMAIN}', 'Diya', 'Rao', 'diya-rao', 'Backend Developer', 'Chennai',
     'junior', 'Python, FastAPI, Django, Docker'),
    (f'kabir.singh@{DEMO_DOMAIN}', 'Kabir', 'Singh', 'kabir-singh', 'Software Engineer', 'Delhi',
     'mid', 'Java, Spring Boot, Python, AWS'),
    (f'meera.iyer@{DEMO_DOMAIN}', 'Meera', 'Iyer', 'meera-iyer', 'Frontend Developer', 'Bengaluru',
     'junior', 'React, TypeScript, Tailwind CSS, Figma'),
]


def sample_pdf(name):
    """A tiny but valid one-page PDF, so 'View resume' works on the demo."""
    text = f'{name} - sample resume (CareerNest demo data)'.replace('(', '[').replace(')', ']')
    stream = f'BT /F1 18 Tf 72 720 Td ({text}) Tj ET'.encode()
    objects = [
        b'<< /Type /Catalog /Pages 2 0 R >>',
        b'<< /Type /Pages /Kids [3 0 R] /Count 1 >>',
        b'<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R '
        b'/Resources << /Font << /F1 5 0 R >> >> >>',
        b'<< /Length %d >>\nstream\n%s\nendstream' % (len(stream), stream),
        b'<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>',
    ]
    pdf, offsets = b'%PDF-1.4\n', []
    for number, body in enumerate(objects, start=1):
        offsets.append(len(pdf))
        pdf += b'%d 0 obj\n%s\nendobj\n' % (number, body)
    xref = len(pdf)
    pdf += b'xref\n0 %d\n0000000000 65535 f \n' % (len(objects) + 1)
    pdf += b''.join(b'%010d 00000 n \n' % offset for offset in offsets)
    pdf += b'trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n' % (len(objects) + 1, xref)
    return pdf


class Command(BaseCommand):
    help = 'Create (or reset) the demo accounts and sample data on the careernest.test domain.'

    @transaction.atomic        # all or nothing: never leave a half-created demo behind
    def handle(self, *args, **options):
        # Uploaded files aren't deleted with their rows, so remove the old sample resumes first
        for old in Candidate.objects.filter(user__email__iendswith=f'@{DEMO_DOMAIN}').exclude(resume=''):
            old.resume.delete(save=False)
        deleted, _ = User.objects.filter(email__iendswith=f'@{DEMO_DOMAIN}').delete()   # CASCADE: jobs, applications…
        if deleted:
            self.stdout.write(f'Removed the old sample data ({deleted} rows).')

        password = settings.DEMO_PASSWORD
        companies = [self.create_company(i, row, password) for i, row in enumerate(COMPANIES)]
        candidates = [self.create_candidate(i, row, password) for i, row in enumerate(CANDIDATES)]
        jobs = [self.create_job(companies[row[0]], row) for row in JOBS]

        backend, frontend = jobs[0], jobs[1]     # jobs[2], the internship, has no applicants yet
        aarav, diya, kabir, meera = candidates
        interview_at = timezone.make_aware(
            datetime.combine(timezone.localdate() + timedelta(days=3), time(11, 0)))

        # A full hiring pipeline on Nimbus Labs' backend job, so the company demo has something to do
        self.apply(aarav, backend, 'interview_scheduled', interview_date=interview_at,
                   interview_note='Video call on Google Meet: 45 minutes, a short Django code review.')
        self.apply(diya, backend, 'shortlisted')
        self.apply(kabir, backend, 'applied')
        self.apply(meera, backend, 'rejected',
                   rejection_reason='We are looking for more backend experience for this role.')
        self.apply(meera, frontend, 'applied')
        # The candidate demo: applications in different stages
        self.apply(aarav, jobs[4], 'offered')
        self.apply(aarav, jobs[5], 'applied')

        Notification.objects.bulk_create([
            Notification(user=aarav.user, title='Interview scheduled',
                         message=f'Nimbus Labs scheduled an interview for "{backend.title}".',
                         link=reverse('dashboard-page')),
            Notification(user=aarav.user, title='You received an offer 🎉',
                         message=f'PixelCraft Studio offered you the "{jobs[4].title}" role.',
                         link=reverse('dashboard-page')),
            Notification(user=companies[0].user, title='New application',
                         message=f'Kabir Singh applied for "{backend.title}".',
                         link=reverse('dashboard-job-applications', args=[backend.pk])),
        ])

        self.stdout.write(self.style.SUCCESS(
            f'Demo ready: {len(companies)} companies, {len(jobs)} jobs, {len(candidates)} candidates.\n'
            f'  Candidate login: {DEMO_CANDIDATE_EMAIL}\n'
            f'  Company login:   {DEMO_COMPANY_EMAIL}\n'
            f'  Password:        {password}'))
        if not settings.DEMO_MODE:
            self.stdout.write(self.style.WARNING('DEMO_MODE is off, so the login page will not show these accounts.'))

    def create_user(self, index, email, password, user_type, first='', last=''):
        is_login = email in (DEMO_CANDIDATE_EMAIL, DEMO_COMPANY_EMAIL)
        return User.objects.create_user(
            username=email, email=email, phone_no=PHONE.format(index + (0 if user_type == 'company' else 50)),
            # password=None gives an "unusable" password: the sample people can't be logged into
            password=password if is_login else None, user_type=user_type, first_name=first, last_name=last)

    def create_company(self, index, row, password):
        email, username, name, location, description, website = row
        return Company.objects.create(
            user=self.create_user(index, email, password, 'company'),
            company_username=username, company_display_name=name, location=location,
            description=description, website=website, contact_email=email,
            otp_verified=True, is_verified=True)          # verified + approved: can post jobs

    def create_candidate(self, index, row, password):
        email, first, last, username, title, location, level, skills = row
        candidate = Candidate(
            user=self.create_user(index, email, password, 'candidate', first, last),
            username=username, job_title=title, location=location, experience_level=level, skills=skills,
            bio=f'{title} who enjoys building reliable web applications and learning new tools.',
            degree='B.E.', field_of_study='Computer Science', university_name='Sample University',
            is_verified=True)
        candidate.resume.save(f'{username}-resume.pdf', ContentFile(sample_pdf(f'{first} {last}')), save=False)
        candidate.save()
        return candidate

    def create_job(self, company, row):
        _, title, category, job_type, location, low, high, experience, skills, description = row
        return Job.objects.create(
            company=company, title=title, category=category, job_type=job_type, location=location,
            min_salary=low, max_salary=high, experience=experience, skills=skills, vacancy=2,
            job_description=description,
            responsibilities='Write clean, tested code\nReview pull requests\nWork with design and product',
            requirements='Strong fundamentals in the listed skills\nGood written communication\nCuriosity',
            benefits='Health insurance\nLearning budget\nFlexible hours')

    def apply(self, candidate, job, status, **extra):
        return Application.objects.create(
            candidate=candidate, job=job, status=status,
            cover_letter='I would love to join your team. My projects on GitHub show my Django and SQL work.',
            **extra)

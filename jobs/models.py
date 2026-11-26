import uuid
from datetime import timedelta
from django.db import models
from django.utils import timezone

STATUS_CHOICES = [('live', 'Live'), ('applications_closed', 'Applications Closed'), ('closed', 'Closed')]
JOB_TYPE_CHOICES = [('full-time', 'Full Time'), ('part-time', 'Part Time'),
                    ('contract', 'Contract'), ('internship', 'Internship'), ('office', 'Office')]
CATEGORY_CHOICES = [('frontend', 'Frontend Developer'), ('backend', 'Backend Developer'),
                    ('fullstack', 'Full Stack Developer'), ('data_science', 'Data Scientist'),
                    ('devops', 'DevOps Engineer'), ('uiux', 'UI/UX Designer'), ('other', 'Other')]  # extend as you like

def default_deadline():  return (timezone.now() + timedelta(days=30)).date()
def default_expiry():    return (timezone.now() + timedelta(days=40)).date()

class Job(models.Model):
    job_id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    company = models.ForeignKey('accounts.Company', on_delete=models.CASCADE, editable=False)
    title = models.CharField(max_length=120)
    job_description = models.TextField()
    location = models.CharField(max_length=100)
    job_type = models.CharField(max_length=20, choices=JOB_TYPE_CHOICES)
    category = models.CharField(max_length=20, choices=CATEGORY_CHOICES, default='other')
    min_salary = models.IntegerField()
    max_salary = models.IntegerField()
    application_deadline = models.DateField(default=default_deadline, blank=True)  # stage 1: stop applications
    terminate_at = models.DateField(default=default_expiry, blank=True)            # stage 2: close the job
    applications_closed = models.BooleanField(default=False)
    terminated = models.BooleanField(default=False, editable=False)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='live', editable=False)
    responsibilities = models.TextField(blank=True)
    requirements = models.TextField(blank=True)
    benefits = models.TextField(blank=True)
    vacancy = models.IntegerField(default=1)
    experience = models.CharField(max_length=400, blank=True)
    skills = models.CharField(max_length=300, blank=True)
    map_url = models.URLField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.title

    def is_accepting_applications(self):
        """Live AND the deadline hasn't passed.
        (Celery Beat flips status at 1 a.m., so on deadline day itself we also check the date.)"""
        return self.status == 'live' and self.application_deadline >= timezone.localdate()

    def skills_list(self):
        """'Python, Django, ' -> ['Python', 'Django'] (templates can't split strings themselves)."""
        return [skill.strip() for skill in self.skills.split(',') if skill.strip()]

    # "One per line" text boxes -> lists for bullet points on the job page
    def responsibilities_list(self):
        return [line.strip('-• ').strip() for line in self.responsibilities.splitlines() if line.strip()]

    def requirements_list(self):
        return [line.strip('-• ').strip() for line in self.requirements.splitlines() if line.strip()]

    def benefits_list(self):
        return [line.strip('-• ').strip() for line in self.benefits.splitlines() if line.strip()]

    @property
    def map_embed_url(self):
        """Only allow real Google Maps embed links inside the <iframe>, never any other website."""
        return self.map_url if self.map_url.startswith('https://www.google.com/maps/embed') else ''
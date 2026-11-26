import uuid

from django.db import models

STATUS_CHOICES = [('applied', 'Applied'), ('shortlisted', 'Shortlisted'), ('rejected', 'Rejected'),
                  ('interview_scheduled', 'Interview Scheduled'), ('interviewed', 'Interviewed'),
                  ('offered', 'Offered')]


class Application(models.Model):
    application_id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    candidate = models.ForeignKey('accounts.Candidate', on_delete=models.CASCADE, editable=False)
    job = models.ForeignKey('jobs.Job', on_delete=models.CASCADE, editable=False)
    cover_letter = models.TextField(null=True, blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='applied')
    rejection_reason = models.TextField(null=True, blank=True)
    interview_date = models.DateTimeField(null=True, blank=True)
    interview_note = models.TextField(max_length=300, null=True, blank=True)
    applied_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        # The database itself refuses a second application from the same candidate to the same job
        constraints = [models.UniqueConstraint(fields=['candidate', 'job'], name='one_application_per_job')]

    def __str__(self):
        return f'{self.candidate} → {self.job}'

    # Which simple status changes a company may make. Scheduling an interview is separate,
    # because it also needs a date (see can_schedule_interview).
    ALLOWED_NEXT = {
        'applied': ['shortlisted', 'offered', 'rejected'],
        'shortlisted': ['offered', 'rejected'],
        'interview_scheduled': ['interviewed', 'offered', 'rejected'],
        'interviewed': ['offered', 'rejected'],
        # 'offered' and 'rejected' are final: no changes allowed
    }

    def allowed_next_statuses(self):
        return self.ALLOWED_NEXT.get(self.status, [])

    def can_schedule_interview(self):
        # interview_scheduled is included so a company can reschedule
        return self.status in ('applied', 'shortlisted', 'interview_scheduled')

    def is_final(self):
        return self.status in ('offered', 'rejected')

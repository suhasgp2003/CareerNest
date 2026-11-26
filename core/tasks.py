from celery import shared_task

@shared_task
def ping():
    print("celery works")
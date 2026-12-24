from django.db import models


def clean_number(raw):
    digits = "".join(ch for ch in str(raw) if ch.isdigit())
    return digits[-10:]


class Contact(models.Model):
    STAGES = ["Enquiry", "Contacted", "Proposal", "Won", "Lost"]

    name = models.CharField(max_length=120)
    phone = models.CharField(max_length=10, unique=True)
    address = models.TextField(blank=True)
    interest = models.CharField("Product or service", max_length=150, blank=True)
    stage = models.CharField(max_length=20, choices=[(s, s) for s in STAGES], default="Enquiry")
    source = models.CharField("Referral or pipeline", max_length=100, blank=True)
    extra = models.JSONField("Custom fields", default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def save(self, *args, **kwargs):
        self.phone = clean_number(self.phone)
        super().save(*args, **kwargs)
        CallLog.objects.filter(phone=self.phone, contact__isnull=True).update(contact=self)

    def __str__(self):
        return f"{self.name} ({self.phone})"


class CallLog(models.Model):
    phone = models.CharField(max_length=10, db_index=True)
    contact = models.ForeignKey(Contact, null=True, blank=True, on_delete=models.SET_NULL)
    handled_by = models.CharField(max_length=150, blank=True)
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.phone} at {self.created_at:%d %b %H:%M}"

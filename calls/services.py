from datetime import timedelta

from django.conf import settings
from django.utils import timezone

from .models import CallLog, Contact


def register_call(phone):
    cutoff = timezone.now() - timedelta(seconds=settings.DUPLICATE_WINDOW)
    if CallLog.objects.filter(phone=phone, created_at__gte=cutoff).exists():
        return None
    contact = Contact.objects.filter(phone=phone).first()
    return CallLog.objects.create(phone=phone, contact=contact)


def opening_line(contact, last_note):
    if contact is None:
        return "New caller. Ask what they are looking for and note it down."
    first_name = contact.name.split()[0]
    if last_note:
        return f"Hi {first_name}, last time we talked about: {last_note[:90]}"
    if contact.interest:
        return f"Hi {first_name}, following up on your interest in {contact.interest}."
    return f"Hi {first_name}, good to hear from you again."


def build_popup(call):
    contact = call.contact
    earlier = CallLog.objects.filter(phone=call.phone).exclude(pk=call.pk)
    last_handled = earlier.exclude(handled_by="").first()
    last_noted = earlier.exclude(notes="").first()
    history = [
        {
            "by": log.handled_by or "Not recorded",
            "when": timezone.localtime(log.created_at).strftime("%d %b, %I:%M %p"),
            "note": log.notes,
        }
        for log in earlier[:3]
    ]
    last_note = last_noted.notes if last_noted else ""

    popup = {
        "call_id": call.pk,
        "phone": call.phone,
        "is_new": contact is None,
        "total_calls": earlier.count() + 1,
        "last_handled_by": "",
        "last_note": last_note,
        "opening_line": opening_line(contact, last_note),
        "time": timezone.localtime(call.created_at).strftime("%d %b, %I:%M %p"),
        "history": history,
        "stages": Contact.STAGES,
    }
    if last_handled:
        when = timezone.localtime(last_handled.created_at).strftime("%d %b")
        popup["last_handled_by"] = f"{last_handled.handled_by} on {when}"
    if contact:
        popup.update(
            name=contact.name,
            address=contact.address,
            interest=contact.interest,
            stage=contact.stage,
            source=contact.source,
        )
    return popup

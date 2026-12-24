import hmac
import json

from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import user_passes_test
from django.db.models import Count, Max, Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods, require_POST

from .forms import ContactForm
from .models import CallLog, Contact, clean_number
from .services import build_popup, register_call

staff_required = user_passes_test(lambda u: u.is_active and u.is_staff, login_url="login")


def staff_name(user):
    return user.get_full_name() or user.get_username()


@staff_required
def dashboard(request):
    today = CallLog.objects.filter(created_at__date=timezone.localdate())
    stats = [
        ("Calls today", today.count()),
        ("New callers", today.filter(contact__isnull=True).count()),
        ("Awaiting notes", today.filter(handled_by="").count()),
        ("Total contacts", Contact.objects.count()),
    ]
    recent = CallLog.objects.select_related("contact")[:15]
    return render(request, "dashboard.html", {"stats": stats, "recent": recent, "page": "dashboard"})


@staff_required
def contact_list(request):
    contacts = Contact.objects.annotate(
        call_count=Count("calllog"), last_call=Max("calllog__created_at")
    ).order_by("-last_call", "name")
    query = request.GET.get("q", "").strip()
    stage = request.GET.get("stage", "")
    if query:
        contacts = contacts.filter(
            Q(name__icontains=query) | Q(phone__icontains=clean_number(query) or query) | Q(interest__icontains=query)
        )
    if stage in Contact.STAGES:
        contacts = contacts.filter(stage=stage)
    context = {"contacts": contacts, "q": query, "stage": stage, "stages": Contact.STAGES, "page": "contacts"}
    return render(request, "contacts.html", context)


@staff_required
def contact_edit(request, pk=None):
    contact = get_object_or_404(Contact, pk=pk) if pk else None
    form = ContactForm(request.POST or None, instance=contact)
    if request.method == "POST" and form.is_valid():
        saved = form.save()
        messages.success(request, "Contact saved.")
        return redirect("contact_edit", pk=saved.pk)
    history = CallLog.objects.filter(contact=contact) if contact else []
    return render(request, "contact.html", {"form": form, "contact": contact, "history": history, "page": "contacts"})


@csrf_exempt
@require_http_methods(["GET", "POST"])
def incoming(request):
    params = request.GET if request.method == "GET" else request.POST
    token = params.get("token", "")
    if not hmac.compare_digest(token.encode(), settings.WEBHOOK_TOKEN.encode()):
        return JsonResponse({"error": "forbidden"}, status=403)

    phone = clean_number(params.get("number", ""))
    if len(phone) != 10:
        return JsonResponse({"error": "invalid number"}, status=400)

    call = register_call(phone)
    if call is None:
        return JsonResponse({"status": "duplicate"})

    async_to_sync(get_channel_layer().group_send)(
        "sales", {"type": "call.incoming", "popup": build_popup(call)}
    )
    return JsonResponse({"status": "ok"})


@require_POST
def save_call(request, call_id):
    if not (request.user.is_authenticated and request.user.is_staff):
        return JsonResponse({"error": "forbidden"}, status=403)
    try:
        body = json.loads(request.body)
    except ValueError:
        return JsonResponse({"error": "invalid json"}, status=400)

    call = get_object_or_404(CallLog, pk=call_id)
    name = str(body.get("name", "")).strip()[:120]
    stage = body.get("stage", "")

    contact = call.contact
    if contact is None and name:
        contact, _ = Contact.objects.get_or_create(
            phone=call.phone,
            defaults={
                "name": name,
                "interest": str(body.get("interest", "")).strip()[:150],
                "source": str(body.get("source", "")).strip()[:100],
            },
        )
        call.refresh_from_db()
    if contact and stage in Contact.STAGES and contact.stage != stage:
        contact.stage = stage
        contact.save(update_fields=["stage"])

    call.notes = str(body.get("notes", "")).strip()[:2000]
    call.handled_by = staff_name(request.user)
    call.save()
    return JsonResponse({"status": "saved"})

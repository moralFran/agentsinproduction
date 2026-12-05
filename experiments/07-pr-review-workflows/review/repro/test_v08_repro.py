"""V8 control django-ctl-21754: reproduce the claim that an empty quoted search ("") on an
IntegerField(choices=..., blank=True) without null=True raises ValueError in the admin changelist."""
from django.contrib import admin
from django.contrib.admin.sites import AdminSite
from django.db import models
from django.test import RequestFactory, SimpleTestCase
from django.test.utils import isolate_apps


class EmptyQuotedSearchRepro(SimpleTestCase):
    @isolate_apps("admin_changelist")
    def test_empty_quoted_search_on_non_null_choices_int(self):
        class Ticket(models.Model):
            status = models.IntegerField(choices=[(1, "Open"), (2, "Closed")], blank=True)

            class Meta:
                app_label = "admin_changelist"

        class TicketAdmin(admin.ModelAdmin):
            search_fields = ["status__exact"]

        ma = TicketAdmin(Ticket, AdminSite())
        request = RequestFactory().get("/admin/admin_changelist/ticket/", {"q": '""'})
        with self.assertRaises(ValueError) as cm:
            ma.get_search_results(request, Ticket.objects.all(), '""')
        print("\nREPRODUCED:", repr(cm.exception))

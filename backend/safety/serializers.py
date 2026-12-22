from django.contrib.auth import get_user_model
from django.utils.translation import gettext as _
from rest_framework import serializers

from books.models import Listing
from chat.models import Message

from .models import Block, Report


class BlockSerializer(serializers.ModelSerializer):
    id = serializers.IntegerField(source="blocked_id")
    display_name = serializers.CharField(source="blocked.display_name")

    class Meta:
        model = Block
        fields = ("id", "display_name", "created_at")


class BlockRequestSerializer(serializers.Serializer):
    user_id = serializers.PrimaryKeyRelatedField(queryset=get_user_model().objects.filter(is_active=True))

    def validate_user_id(self, user):
        if user == self.context["request"].user:
            raise serializers.ValidationError(_("You can't block yourself."))
        return user


class ReportRequestSerializer(serializers.Serializer):
    """{kind, id, reason, details?}: only things the reporter can really see, and never their own."""

    kind = serializers.ChoiceField(choices=Report.Kind.choices)
    id = serializers.IntegerField()
    reason = serializers.ChoiceField(choices=Report.Reason.choices)
    details = serializers.CharField(required=False, allow_blank=True, default="", max_length=1000)

    def validate(self, attrs):
        me = self.context["request"].user
        if attrs["kind"] == Report.Kind.LISTING:
            found = Listing.objects.visible_to(me).exclude(owner=me)
        elif attrs["kind"] == Report.Kind.MESSAGE:
            found = Message.objects.filter(conversation__participants__user=me, sender__isnull=False).exclude(sender=me)
        else:
            found = get_user_model().objects.filter(is_active=True).exclude(pk=me.pk)
        target = found.filter(pk=attrs.pop("id")).first()
        if target is None:
            raise serializers.ValidationError(_("This is no longer here to report."))
        return {**attrs, "target": target}

from rest_framework import serializers

from apps.academics.models import Section

from .models import PushDevice


class PushDeviceRegisterSerializer(serializers.Serializer):
    token = serializers.CharField(max_length=512, min_length=20)
    section = serializers.SlugRelatedField(slug_field="code", queryset=Section.objects.all())
    subsection = serializers.ChoiceField(choices=PushDevice.SUBSECTION_CHOICES, default="both")


class PushDeviceUnregisterSerializer(serializers.Serializer):
    token = serializers.CharField(max_length=512, min_length=10)

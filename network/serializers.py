import math
from datetime import datetime, time
from datetime import timezone as dt_timezone

from django.utils.dateparse import parse_date
from rest_framework import serializers
from rest_framework.validators import UniqueValidator

from .models import Edge, Node, RouteQuery


class NodeSerializer(serializers.ModelSerializer):
    name = serializers.CharField(
        max_length=255,
        validators=[UniqueValidator(queryset=Node.objects.all(), message='A node with this name already exists.')],
    )

    class Meta:
        model = Node
        fields = ['id', 'name']


class NodeNameField(serializers.SlugRelatedField):
    """Accepts and returns a node by its name instead of its id."""

    default_error_messages = {
        'does_not_exist': 'Node "{value}" not found.',
        'invalid': 'Must be a node name.',
    }

    def __init__(self, **kwargs):
        super().__init__(slug_field='name', queryset=Node.objects.all(), **kwargs)

    def to_internal_value(self, data):
        # Names are stored trimmed, so " ServerA " finds ServerA. Matching is case-sensitive.
        if isinstance(data, str):
            data = data.strip()
        return super().to_internal_value(data)


class EdgeSerializer(serializers.ModelSerializer):
    source = NodeNameField()
    destination = NodeNameField()
    latency = serializers.FloatField()

    class Meta:
        model = Edge
        fields = ['id', 'source', 'destination', 'latency']
        # Duplicate check is done in validate() for a clearer message.
        validators = []

    def validate_latency(self, value):
        if not math.isfinite(value):
            raise serializers.ValidationError('Latency must be a finite number.')
        if value <= 0:
            raise serializers.ValidationError('Latency must be greater than 0.')
        return value

    def validate(self, attrs):
        source, destination = attrs['source'], attrs['destination']
        if source == destination:
            raise serializers.ValidationError('Source and destination must be different nodes.')
        if Edge.objects.filter(source=source, destination=destination).exists():
            raise serializers.ValidationError(
                f'An edge from {source.name} to {destination.name} already exists.'
            )
        return attrs


class ShortestRouteRequestSerializer(serializers.Serializer):
    source = NodeNameField()
    destination = NodeNameField()


class ShortestRouteResponseSerializer(serializers.Serializer):
    """Response shape of POST /routes/shortest (used for the API docs)."""

    total_latency = serializers.FloatField()
    path = serializers.ListField(child=serializers.CharField())


class ErrorSerializer(serializers.Serializer):
    """The {"error": "..."} body of 404 responses (used for the API docs)."""

    error = serializers.CharField()


class RouteQuerySerializer(serializers.ModelSerializer):
    class Meta:
        model = RouteQuery
        fields = ['id', 'source', 'destination', 'total_latency', 'path', 'created_at']


class DayOrDateTimeField(serializers.DateTimeField):
    """Accepts a full ISO 8601 timestamp, or a bare date like 2026-02-20.

    A bare date means a whole UTC day: its start (00:00:00) for a lower
    bound, its end (23:59:59.999999) for an upper bound.
    """

    def __init__(self, end_of_day=False, **kwargs):
        self.end_of_day = end_of_day
        super().__init__(**kwargs)

    def to_internal_value(self, value):
        if isinstance(value, str):
            try:
                day = parse_date(value.strip())
            except ValueError:  # looks like a date but isn't one, e.g. 2026-02-30
                self.fail('invalid', format='YYYY-MM-DD or an ISO 8601 timestamp')
            if day is not None:
                clock = time.max if self.end_of_day else time.min
                return datetime.combine(day, clock, tzinfo=dt_timezone.utc)
        return super().to_internal_value(value)


class HistoryFilterSerializer(serializers.Serializer):
    """Validates the optional query parameters of GET /routes/history."""

    source = serializers.CharField(required=False, help_text='Only lookups from this node.')
    destination = serializers.CharField(required=False, help_text='Only lookups to this node.')
    limit = serializers.IntegerField(
        required=False, min_value=1, help_text='Return at most this many (newest first).'
    )
    date_from = DayOrDateTimeField(
        required=False,
        help_text='Inclusive. A timestamp (2026-02-20T14:00:00Z) or a date (2026-02-20 = from 00:00 UTC).',
    )
    date_to = DayOrDateTimeField(
        required=False,
        end_of_day=True,
        help_text='Inclusive. A timestamp (2026-02-20T14:00:00Z) or a date (2026-02-20 = until 23:59:59 UTC).',
    )

    def validate(self, attrs):
        date_from, date_to = attrs.get('date_from'), attrs.get('date_to')
        if date_from and date_to and date_from > date_to:
            raise serializers.ValidationError('date_from must be before date_to.')
        return attrs

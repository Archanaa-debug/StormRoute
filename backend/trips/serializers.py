from decimal import Decimal
from rest_framework import serializers


class TripRequestSerializer(serializers.Serializer):

    origin = serializers.CharField(
        max_length=200,
        trim_whitespace=True
    )

    destination = serializers.CharField(
        max_length=200,
        trim_whitespace=True
    )

    departure_datetime = serializers.DateTimeField()

    load_weight = serializers.DecimalField(
        max_digits=10,
        decimal_places=2,
        min_value=Decimal("0.01")
    )

    checkpoint_interval = serializers.ChoiceField(
        choices=[10, 25, 50]
    )
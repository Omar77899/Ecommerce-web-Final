from rest_framework import serializers


class StockAdjustmentSerializer(serializers.Serializer):
    variant = serializers.IntegerField(min_value=1)
    change = serializers.IntegerField()  # positive = add, negative = remove
    note = serializers.CharField(required=False, allow_blank=True, max_length=255)

    def validate_change(self, value):
        if value == 0:
            raise serializers.ValidationError("Change cannot be zero.")
        return value


from django.db import transaction
from rest_framework import serializers
from .models import *


# --------------------------------------------------
# Category Serializer
# --------------------------------------------------

class CategorySerializer(serializers.ModelSerializer):

    children = serializers.SerializerMethodField()

    class Meta:
        model = Category
        fields = [
            "id",
            "name",
            "slug",
            "description",
            "parent",
            "children",
            "is_active",
        ]

    def get_children(self, obj):
        children = obj.children.all()
        return CategorySerializer(
            children,
            many=True,
            context=self.context
        ).data

    def validate(self, attrs):
        parent = attrs.get(
            "parent",
            self.instance.parent if self.instance else None
        )

        if self.instance and parent:
            if parent.pk == self.instance.pk:
                raise serializers.ValidationError({
                    "parent": "A category cannot be its own parent."
                })

            # Prevent circular category hierarchy
            current = parent

            while current:
                if current.pk == self.instance.pk:
                    raise serializers.ValidationError({
                        "parent": "Circular category hierarchy is not allowed."
                    })

                current = current.parent

        return attrs


# --------------------------------------------------
# Product Image Serializer
# --------------------------------------------------

class ProductImageSerializer(serializers.ModelSerializer):
    class Meta:
        model = ProductImage
        fields = [
            "id",
            "product",
            "image",
            "alt_text",
            "is_primary",
            "created_at",
            "updated_at",
        ]

        read_only_fields = [
            "id",
            "product",
            "created_at",
            "updated_at",
        ]

    def create(self, validated_data):
        with transaction.atomic():

            if validated_data.get("is_primary", False):
                ProductImage.objects.filter(
                    product=validated_data["product"],
                    is_primary=True
                ).update(is_primary=False)

            return super().create(validated_data)

    def update(self, instance, validated_data):
        with transaction.atomic():

            if validated_data.get("is_primary", instance.is_primary):
                ProductImage.objects.filter(
                    product=instance.product,
                    is_primary=True
                ).exclude(
                    pk=instance.pk
                ).update(is_primary=False)

            return super().update(instance, validated_data)


# --------------------------------------------------
# Product Variant Serializer
# --------------------------------------------------

class ProductVariantSerializer(serializers.ModelSerializer):

    final_price = serializers.SerializerMethodField()

    class Meta:
        model = ProductVariant
        fields = [
            "id",
            "product",
            "size",
            "color",
            "sku",
            "price",
            "final_price",
            "stock",
            "is_default",
            "is_active",
        ]

    def get_final_price(self, obj):
        return obj.get_price()

    def validate(self, attrs):
        product = attrs.get(
            "product",
            getattr(self.instance, "product", None)
        )

        is_default = attrs.get(
            "is_default",
            getattr(self.instance, "is_default", False)
        )

        if product and is_default:
            existing = ProductVariant.objects.filter(
                product=product,
                is_default=True
            )

            if self.instance:
                existing = existing.exclude(pk=self.instance.pk)

            if existing.exists():
                raise serializers.ValidationError({
                    "is_default": "This product already has a default variant."
                })

        return attrs


# --------------------------------------------------
# Dynamic Product Attribute Serializer
# --------------------------------------------------

class ProductAttributeValueSerializer(serializers.ModelSerializer):

    attribute_name = serializers.CharField(
        source="attribute.name",
        read_only=True
    )

    class Meta:
        model = ProductAttributeValue
        fields = [
            "id",
            "attribute",
            "attribute_name",
            "value",
        ]
        read_only_fields = ["id", "attribute_name"]

    def validate(self, attrs):
        attribute = attrs.get(
            "attribute",
            getattr(self.instance, "attribute", None)
        )
        value = attrs.get("value", getattr(self.instance, "value", None))

        if attribute and value is not None:
            data_type = attribute.data_type

            if data_type == "number":
                try:
                    from decimal import Decimal, InvalidOperation
                    number = Decimal(str(value))
                    if not number.is_finite():
                        raise InvalidOperation
                except (InvalidOperation, ValueError):
                    raise serializers.ValidationError({
                        "value": f"{attribute.name} must be a valid number."
                    })

            elif data_type == "boolean":
                normalized = str(value).strip().lower()
                if normalized not in ["true", "false"]:
                    raise serializers.ValidationError({
                        "value": f"{attribute.name} must be true or false."
                    })
                attrs["value"] = normalized

            elif data_type == "text":
                attrs["value"] = str(value)

        return attrs


# --------------------------------------------------
# Product Read Serializer
# --------------------------------------------------

class ProductReadSerializer(serializers.ModelSerializer):

    category = CategorySerializer(read_only=True)

    images = ProductImageSerializer(
        many=True,
        read_only=True
    )

    variants = ProductVariantSerializer(
        many=True,
        read_only=True
    )

    attribute_values = ProductAttributeValueSerializer(
        many=True,
        read_only=True
    )

    class Meta:
        model = Product
        fields = [
            "id",
            "category",
            "name",
            "slug",
            "description",
            "sku",
            "price",
            "status",
            "images",
            "variants",
            "attribute_values",
            "created_at",
            "updated_at",
        ]


# --------------------------------------------------
# Product Write Serializer
# --------------------------------------------------

class ProductWriteSerializer(serializers.ModelSerializer):

    attribute_values = ProductAttributeValueSerializer(
        many=True,
        required=False
    )

    class Meta:
        model = Product
        fields = [
            "id",
            "category",
            "name",
            "slug",
            "description",
            "sku",
            "price",
            "status",
            "attribute_values",
        ]
        read_only_fields = ["id"]

    def validate(self, attrs):
        category = attrs.get(
            "category",
            self.instance.category if self.instance else None
        )
        attributes = attrs.get("attribute_values", None)

        # On create, validate the submitted values (empty list if omitted).
        # On update, omitted attribute_values means keep existing values.
        if self.instance is None:
            attributes_to_check = attributes or []
        elif attributes is not None:
            attributes_to_check = attributes
        elif category != self.instance.category:
            raise serializers.ValidationError({
                "attribute_values": (
                    "Provide attribute_values when changing the product category."
                )
            })
        else:
            attributes_to_check = None

        if attributes_to_check is not None:
            allowed_ids = set(
                CategoryAttribute.objects.filter(
                    category=category
                ).values_list("attribute_id", flat=True)
            )

            submitted_ids = [
                item["attribute"].id for item in attributes_to_check
            ]

            if len(submitted_ids) != len(set(submitted_ids)):
                raise serializers.ValidationError({
                    "attribute_values": "Duplicate attributes are not allowed."
                })

            invalid_ids = set(submitted_ids) - allowed_ids
            if invalid_ids:
                raise serializers.ValidationError({
                    "attribute_values": (
                        "One or more attributes are not assigned to this category."
                    )
                })

            required_ids = set(
                CategoryAttribute.objects.filter(
                    category=category,
                    is_required=True
                ).values_list("attribute_id", flat=True)
            )
            missing_ids = required_ids - set(submitted_ids)

            if missing_ids:
                missing_names = list(
                    Attribute.objects.filter(id__in=missing_ids)
                    .order_by("name")
                    .values_list("name", flat=True)
                )
                raise serializers.ValidationError({
                    "attribute_values": {
                        "missing_required_attributes": missing_names
                    }
                })

        return attrs

    @transaction.atomic
    def create(self, validated_data):
        attributes = validated_data.pop("attribute_values", [])
        product = Product.objects.create(**validated_data)

        ProductAttributeValue.objects.bulk_create([
            ProductAttributeValue(product=product, **item)
            for item in attributes
        ])
        return product

    @transaction.atomic
    def update(self, instance, validated_data):
        attributes = validated_data.pop("attribute_values", None)

        for key, value in validated_data.items():
            setattr(instance, key, value)
        instance.save()

        if attributes is not None:
            instance.attribute_values.all().delete()
            ProductAttributeValue.objects.bulk_create([
                ProductAttributeValue(product=instance, **item)
                for item in attributes
            ])

        return instance


class AttributeSerializer(serializers.ModelSerializer):
    class Meta:
        model = Attribute
        fields = "__all__"


class CategoryAttributeSerializer(serializers.ModelSerializer):
    class Meta:
        model = CategoryAttribute
        fields = "__all__"
        read_only_fields = ["category"]

    def validate(self, attrs):
        attribute = attrs.get(
            "attribute",
            self.instance.attribute if self.instance else None
        )

        if self.instance:
            category_id = self.instance.category_id
        else:
            category_id = self.context["view"].kwargs.get("category_id")

        if CategoryAttribute.objects.filter(
            category_id=category_id,
            attribute=attribute
        ).exclude(
            pk=self.instance.pk if self.instance else None
        ).exists():
            raise serializers.ValidationError(
                "This attribute is already assigned to this category."
            )

        return attrs
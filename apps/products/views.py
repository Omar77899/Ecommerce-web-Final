
from django.shortcuts import get_object_or_404

from rest_framework import generics
from rest_framework.permissions import AllowAny, IsAdminUser
from rest_framework.exceptions import ValidationError
from rest_framework.parsers import MultiPartParser, FormParser, JSONParser
from .models import *
from .serializers import *
from .permissions import IsAdminOrReadOnly

# --------------------------------------------------
# Category List
# --------------------------------------------------

class CategoryListCreateView(generics.ListCreateAPIView):

    serializer_class = CategorySerializer
    permission_classes = [IsAdminOrReadOnly]

    def get_queryset(self):

        queryset = Category.objects.all()

        if self.request.user.is_staff:
            return queryset

        return queryset.filter(is_active=True)

class CategoryDetailView(generics.RetrieveUpdateDestroyAPIView):
    queryset = Category.objects.all()
    serializer_class = CategorySerializer
    permission_classes = [IsAdminOrReadOnly]

    def get_queryset(self):
        queryset = Category.objects.all()

        if self.request.user.is_staff:
            return queryset

        return queryset.filter(is_active=True)

    def perform_destroy(self, instance):
        if instance.products.exists():
            from rest_framework.exceptions import ValidationError

            raise ValidationError(
                "This category contains products. Delete or move those products first."
            )

        instance.delete()

# --------------------------------------------------
# Product List and Create
# --------------------------------------------------

class ProductListCreateView(generics.ListCreateAPIView):

    queryset = (
        Product.objects
        .filter(status="active", category__is_active=True)
        .select_related("category")
        .prefetch_related(
            "images",
            "variants",
            "attribute_values__attribute"
        )
    )

    permission_classes = [IsAdminOrReadOnly]

    filterset_fields = [
        "category",
        "status",
        "price",
    ]

    search_fields = [
        "name",
        "sku",
        "description",
    ]

    ordering_fields = [
        "name",
        "price",
        "created_at",
    ]

    ordering = ["-created_at"]

    def get_queryset(self):

        queryset = super().get_queryset()

        if self.request.user.is_staff:
            queryset = Product.objects.all().select_related(
                "category"
            ).prefetch_related(
                "images",
                "variants",
                "attribute_values__attribute"
            )

        return queryset

    def get_serializer_class(self):

        if self.request.method == "POST":
            return ProductWriteSerializer

        return ProductReadSerializer


# --------------------------------------------------
# Product Retrieve, Update and Delete
# --------------------------------------------------

class ProductDetailView(generics.RetrieveUpdateDestroyAPIView):

    queryset = Product.objects.select_related(
        "category"
    ).prefetch_related(
        "images",
        "variants",
        "attribute_values__attribute"
    )

    permission_classes = [IsAdminOrReadOnly]

    def get_queryset(self):
        queryset = super().get_queryset()
        if self.request.user.is_staff:
            return queryset
        return queryset.filter(status="active", category__is_active=True)

    def get_serializer_class(self):

        if self.request.method in ["PUT", "PATCH"]:
            return ProductWriteSerializer

        return ProductReadSerializer


# --------------------------------------------------
# Product Variant List and Create
# --------------------------------------------------

class ProductVariantListCreateView(generics.ListCreateAPIView):

    serializer_class = ProductVariantSerializer

    permission_classes = [IsAdminUser]

    def get_queryset(self):

        return ProductVariant.objects.filter(
            product_id=self.kwargs["product_id"]
        )

    def perform_create(self, serializer):
        product = get_object_or_404(
            Product,
            pk=self.kwargs["product_id"]
        )

        serializer.save(product=product)


# --------------------------------------------------
# Product Variant Retrieve, Update and Delete
# --------------------------------------------------

class ProductVariantDetailView(generics.RetrieveUpdateDestroyAPIView):

    serializer_class = ProductVariantSerializer

    permission_classes = [IsAdminUser]

    def get_queryset(self):

        return ProductVariant.objects.all()



class AttributeListCreateView(generics.ListCreateAPIView):
    queryset = Attribute.objects.all()
    serializer_class = AttributeSerializer
    permission_classes = [IsAdminOrReadOnly]


class AttributeDetailView(generics.RetrieveUpdateDestroyAPIView):
    queryset = Attribute.objects.all()
    serializer_class = AttributeSerializer
    permission_classes = [IsAdminOrReadOnly]

    def perform_destroy(self, instance):
        if instance.category_attributes.exists():
            raise ValidationError(
                "This attribute is assigned to a category. "
                "Remove its category assignments first."
            )

        if instance.product_values.exists():
            raise ValidationError(
                "This attribute is used by products and cannot be deleted."
            )

        instance.delete()


class CategoryAttributeListCreateView(generics.ListCreateAPIView):
    serializer_class = CategoryAttributeSerializer
    permission_classes = [IsAdminOrReadOnly]

    def get_queryset(self):
        return CategoryAttribute.objects.filter(
            category_id=self.kwargs["category_id"]
        )

    def perform_create(self, serializer):
        category = generics.get_object_or_404(
            Category,
            pk=self.kwargs["category_id"]
        )

        serializer.save(category=category)


class CategoryAttributeDetailView(generics.RetrieveUpdateDestroyAPIView):
    queryset = CategoryAttribute.objects.all()
    serializer_class = CategoryAttributeSerializer
    permission_classes = [IsAdminOrReadOnly]


# --------------------------------------------------
# Product Image Upload
# --------------------------------------------------
class ProductImageListCreateView(generics.ListCreateAPIView):
    serializer_class = ProductImageSerializer
    permission_classes = [IsAdminOrReadOnly]

    parser_classes = [
        MultiPartParser,
        FormParser,
        JSONParser,
    ]

    def get_queryset(self):
        return ProductImage.objects.filter(
            product_id=self.kwargs["product_id"]
        )

    def perform_create(self, serializer):
        product = get_object_or_404(
            Product,
            pk=self.kwargs["product_id"]
        )

        serializer.save(product=product)


class ProductImageDetailView(generics.RetrieveUpdateDestroyAPIView):
    queryset = ProductImage.objects.select_related("product")
    serializer_class = ProductImageSerializer
    permission_classes = [IsAdminOrReadOnly]

    parser_classes = [
        MultiPartParser,
        FormParser,
        JSONParser,
    ]
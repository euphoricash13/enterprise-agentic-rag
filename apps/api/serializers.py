from rest_framework import serializers


class QueryRequestSerializer(serializers.Serializer):
    query = serializers.CharField(max_length=2000)
    user_id = serializers.CharField(max_length=128, default="anonymous")
    roles = serializers.ListField(
        child=serializers.CharField(max_length=64),
        default=list,
        required=False,
    )
    clearance_level = serializers.IntegerField(min_value=1, max_value=4, required=False, allow_null=True)


class IngestRequestSerializer(serializers.Serializer):
    doc_id = serializers.CharField(max_length=128)
    title = serializers.CharField(max_length=512)
    content = serializers.CharField()
    source = serializers.CharField(max_length=256, default="internal", required=False)
    required_roles = serializers.ListField(
        child=serializers.CharField(max_length=64),
        default=list,
        required=False,
    )
    clearance_level = serializers.IntegerField(min_value=1, max_value=4, default=1, required=False)
    relations = serializers.ListField(
        child=serializers.ListField(child=serializers.CharField(), min_length=3, max_length=3),
        default=list,
        required=False,
    )

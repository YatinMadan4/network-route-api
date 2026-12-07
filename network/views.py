from django.db import IntegrityError
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiExample, OpenApiParameter, OpenApiResponse, extend_schema
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Edge, Node, RouteQuery
from .serializers import (
    EdgeSerializer,
    ErrorSerializer,
    HistoryFilterSerializer,
    NodeSerializer,
    RouteQuerySerializer,
    ShortestRouteRequestSerializer,
    ShortestRouteResponseSerializer,
)
from .services import find_shortest_route

# Shared pieces for the API docs at /docs.
VALIDATION_ERROR = OpenApiResponse(
    OpenApiTypes.OBJECT,
    description='Validation failed. Body maps each bad field to its messages, '
                'e.g. {"name": ["A node with this name already exists."]}.',
)
ID_PARAM = OpenApiParameter('id', OpenApiTypes.INT, OpenApiParameter.PATH, description='The id to delete.')


def _create(serializer_class, request, duplicate_message):
    serializer = serializer_class(data=request.data)
    serializer.is_valid(raise_exception=True)
    try:
        serializer.save()
    except IntegrityError:
        # Two identical requests raced past validation; the DB constraint caught it.
        return Response({'non_field_errors': [duplicate_message]}, status=status.HTTP_400_BAD_REQUEST)
    return Response(serializer.data, status=status.HTTP_201_CREATED)


def _delete(model, pk, label):
    deleted, _ = model.objects.filter(pk=pk).delete()
    if not deleted:
        return Response({'error': f'{label} {pk} not found'}, status=status.HTTP_404_NOT_FOUND)
    return Response(status=status.HTTP_204_NO_CONTENT)


class NodeListCreateView(APIView):
    """GET /nodes, POST /nodes"""

    @extend_schema(tags=['Nodes'], summary='List all nodes', responses=NodeSerializer(many=True))
    def get(self, request):
        return Response(NodeSerializer(Node.objects.order_by('id'), many=True).data)

    @extend_schema(
        tags=['Nodes'],
        summary='Add a node',
        request=NodeSerializer,
        responses={201: NodeSerializer, 400: VALIDATION_ERROR},
        examples=[OpenApiExample('ServerA', value={'name': 'ServerA'}, request_only=True)],
    )
    def post(self, request):
        return _create(NodeSerializer, request, 'A node with this name already exists.')


class NodeDetailView(APIView):
    """DELETE /nodes/{id} (also removes every edge into or out of the node)"""

    @extend_schema(
        tags=['Nodes'],
        summary='Delete a node and all its edges',
        parameters=[ID_PARAM],
        responses={204: None, 404: ErrorSerializer},
    )
    def delete(self, request, pk):
        return _delete(Node, pk, 'Node')


class EdgeListCreateView(APIView):
    """GET /edges, POST /edges"""

    @extend_schema(tags=['Edges'], summary='List all edges', responses=EdgeSerializer(many=True))
    def get(self, request):
        edges = Edge.objects.select_related('source', 'destination').order_by('id')
        return Response(EdgeSerializer(edges, many=True).data)

    @extend_schema(
        tags=['Edges'],
        summary='Add a one-way edge',
        description='Source and destination are node names. Latency must be greater than 0.',
        request=EdgeSerializer,
        responses={201: EdgeSerializer, 400: VALIDATION_ERROR},
        examples=[
            OpenApiExample(
                'ServerA to ServerB',
                value={'source': 'ServerA', 'destination': 'ServerB', 'latency': 12.5},
                request_only=True,
            )
        ],
    )
    def post(self, request):
        return _create(EdgeSerializer, request, 'This edge already exists.')


class EdgeDetailView(APIView):
    """DELETE /edges/{id}"""

    @extend_schema(
        tags=['Edges'],
        summary='Delete an edge',
        parameters=[ID_PARAM],
        responses={204: None, 404: ErrorSerializer},
    )
    def delete(self, request, pk):
        return _delete(Edge, pk, 'Edge')


class ShortestRouteView(APIView):
    """POST /routes/shortest"""

    @extend_schema(
        tags=['Routes'],
        summary='Find the lowest-latency route',
        description='Ties go to the route with fewer hops, then to the alphabetically first path. '
                    'Every successful lookup is saved to the history.',
        request=ShortestRouteRequestSerializer,
        responses={
            200: ShortestRouteResponseSerializer,
            400: VALIDATION_ERROR,
            404: OpenApiResponse(ErrorSerializer, description='Both nodes exist but no path joins them.'),
        },
        examples=[
            OpenApiExample(
                'ServerA to ServerD',
                value={'source': 'ServerA', 'destination': 'ServerD'},
                request_only=True,
            )
        ],
    )
    def post(self, request):
        serializer = ShortestRouteRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        source = serializer.validated_data['source'].name
        destination = serializer.validated_data['destination'].name

        result = find_shortest_route(source, destination)
        if result is None:
            return Response(
                {'error': f'No path exists between {source} and {destination}'},
                status=status.HTTP_404_NOT_FOUND,
            )

        total_latency, path = result
        return Response({'total_latency': total_latency, 'path': path})


class RouteHistoryView(APIView):
    """GET /routes/history?source=&destination=&limit=&date_from=&date_to="""

    @extend_schema(
        tags=['Routes'],
        summary='List past route lookups',
        description='Successful lookups only, newest first.',
        parameters=[HistoryFilterSerializer],
        responses={200: RouteQuerySerializer(many=True), 400: VALIDATION_ERROR},
    )
    def get(self, request):
        filters = HistoryFilterSerializer(data=request.query_params)
        filters.is_valid(raise_exception=True)
        params = filters.validated_data

        queries = RouteQuery.objects.all()  # newest first (model ordering)
        if 'source' in params:
            queries = queries.filter(source=params['source'])
        if 'destination' in params:
            queries = queries.filter(destination=params['destination'])
        if 'date_from' in params:
            queries = queries.filter(created_at__gte=params['date_from'])
        if 'date_to' in params:
            queries = queries.filter(created_at__lte=params['date_to'])
        if 'limit' in params:
            queries = queries[: params['limit']]

        return Response(RouteQuerySerializer(queries, many=True).data)

from django.db import models


class Node(models.Model):
    """A server in the network, e.g. "ServerA"."""

    name = models.CharField(max_length=255, unique=True)

    def __str__(self):
        return self.name


class Edge(models.Model):
    """A one-way link from source to destination with a latency cost.

    Edges are directed: A -> B does not let you travel B -> A.
    Add a second edge for the reverse direction.
    """

    source = models.ForeignKey(Node, on_delete=models.CASCADE, related_name='outgoing_edges')
    destination = models.ForeignKey(Node, on_delete=models.CASCADE, related_name='incoming_edges')
    latency = models.FloatField()

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['source', 'destination'], name='unique_edge'),
            models.CheckConstraint(condition=models.Q(latency__gt=0), name='latency_positive'),
        ]

    def __str__(self):
        return f'{self.source} -> {self.destination} ({self.latency})'


class RouteQuery(models.Model):
    """One successful shortest-route lookup, kept for the history endpoint.

    Node names are stored as plain strings (not foreign keys) so the
    record stays readable even if the nodes change later.
    """

    source = models.CharField(max_length=255, db_index=True)
    destination = models.CharField(max_length=255, db_index=True)
    total_latency = models.FloatField()
    path = models.JSONField()
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ['-created_at', '-id']

    def __str__(self):
        return f'{self.source} -> {self.destination} @ {self.created_at}'

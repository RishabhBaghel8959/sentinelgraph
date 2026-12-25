import networkx as nx
import pandas as pd

from sentinelgraph.data.schema import validate_transactions


def build_entity_graph(transactions: pd.DataFrame) -> nx.DiGraph:
    """Build a directed account graph with aggregated observed transfer statistics."""
    data = validate_transactions(transactions, require_label="is_fraud" in transactions.columns)
    graph = nx.DiGraph()
    for row in data.itertuples(index=False):
        sender, receiver = str(row.sender_id), str(row.receiver_id)
        graph.add_node(sender, entity_type="account")
        graph.add_node(receiver, entity_type="account")
        if graph.has_edge(sender, receiver):
            edge = graph[sender][receiver]
            edge["transaction_count"] += 1
            edge["total_amount"] += float(row.amount)
        else:
            graph.add_edge(sender, receiver, transaction_count=1, total_amount=float(row.amount))
    return graph

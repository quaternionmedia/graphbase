from fastapi.testclient import TestClient
from main import graphdb

# ensure that tests are ran using a blank database
# to get complete success


# set client to connect to database container
client = TestClient(graphdb)


#TODO: graphdb.routes is a list of BaseRoute objects, path is only an attribute of Route objects
# Code has depreciation warning for this attribute

# ensure that the root route returns a list of routes
# def test_read_main():
#     response = client.get("/")
#     assert response.status_code == 200
#     assert isinstance(response.json(), list)
#     for route in response.json():
#         assert isinstance(route, str)
#         assert route.startswith("/")


# ensure that the graph collection is empty
def test_list_graphs_empty():
    response = client.get("/graphs")
    assert response.status_code == 200
    assert response.json() == []


# ensure that we can create a graph
def test_create_graph():
    response = client.post("/graph/test")
    assert response.status_code == 200
    assert response.json() == {"message": "Graph created successfully"}


# ensure that we can list the graph we just created
def test_list_graphs():
    response = client.get("/graphs")
    assert response.status_code == 200
    assert response.json() == ["test"]


# ensure that we can read the graph we just created
def test_read_graph():
    response = client.get("/graph/test")
    assert response.status_code == 200
    assert response.json() == {
        "directed": False,
        "multigraph": True,
        "graph": {},
        "nodes": [],
        "links": [],
    }


# ensure that we can create a node in the graph
def test_create_node():
    response = client.post("/graph/test/node?node_id=1")
    assert response.status_code == 200
    assert response.json() == {"message": "Node created successfully"}


# ensure that we can read the graph with the new node
def test_read_graph_with_node():
    response = client.get("/graph/test")
    assert response.status_code == 200
    assert response.json() == {
        "directed": False,
        "multigraph": True,
        "graph": {},
        "nodes": [{"id": "1"}],
        "links": [],
    }


# ensure that we can create an edge in the graph
def test_create_edge():
    response = client.post("/graph/test/edge?source=1&target=1")
    assert response.status_code == 200
    assert response.json() == {"message": "Edge created successfully"}


# ensure that we can read the graph with the new edge
def test_read_graph_with_edge():
    response = client.get("/graph/test")
    assert response.status_code == 200
    assert response.json() == {
        "directed": False,
        "multigraph": True,
        "graph": {},
        "nodes": [{"id": "1"}],
        "links": [{"key": 0, "source": "1", "target": "1"}],
    }


# ensure that we can delete the edge in the graph
def test_delete_edge():
    response = client.delete("/graph/test/edge?source=1&target=1")
    assert response.status_code == 200
    assert response.json() == {"message": "Edge deleted successfully"}


# ensure that we can read the graph without the edge
def test_read_graph_without_edge():
    response = client.get("/graph/test")
    assert response.status_code == 200
    assert response.json() == {
        "directed": False,
        "multigraph": True,
        "graph": {},
        "nodes": [{"id": "1"}],
        "links": [],
    }


# ensure that we can delete the node in the graph
def test_delete_node():
    response = client.delete("/graph/test/node?node_id=1")
    assert response.status_code == 200
    assert response.json() == {"message": "Node deleted successfully"}


# ensure that we can read the graph without the node
def test_read_graph_without_node():
    response = client.get("/graph/test")
    assert response.status_code == 200
    assert response.json() == {
        "directed": False,
        "multigraph": True,
        "graph": {},
        "nodes": [],
        "links": [],
    }


# ensure that we can delete the graph
def test_delete_graph():
    response = client.delete("/graph/test")
    assert response.status_code == 200
    assert response.json() == {"message": "Graph deleted successfully"}


# ensure that the graph collection is empty again
def test_list_graphs_empty_again():
    response = client.get("/graphs")
    assert response.status_code == 200
    assert response.json() == []

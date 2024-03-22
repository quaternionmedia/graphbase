from fastapi import FastAPI, HTTPException, APIRouter
from fastapi.middleware.cors import CORSMiddleware
from pymongo import MongoClient
from pymongo.collection import ReturnDocument
import networkx as nx


graphdb = APIRouter()

# Create MongoDB client instance and connect to the database
# client = MongoClient("mongodb://root:example@localhost:27017/?authSource=admin")

# This is using the container network so
# the two containers can talk to each other
client = MongoClient("mongodb://mongodb:27017/")

db = client["graphbase"]
graph_collection = db["graph"]

# Check if the index exists before creating it
index_name = "name_1"  # Name of the index, 'name_1' for an index on the 'name' field
if index_name not in graph_collection.index_information():
    # Ensure that there is an index on the 'name' field of the graph documents for efficient retrieval
    graph_collection.create_index("name", unique=True)


# Utility function to take NetworkX graph json data and structure it for MongoDB
def prepare_graph_data(name, graph_data):
    return {"name": name, "nodes": graph_data["nodes"], "edges": graph_data["links"]}


# Utility function to serialize NetworkX graph to a structure suitable for MongoDB
def serialize_graph(name, graph):
    data = nx.node_link_data(graph)
    return {"name": name, "nodes": data["nodes"], "edges": data["links"]}


# Utility function to deserialize MongoDB document to a NetworkX graph
def deserialize_graph(document):
    data = {"nodes": document["nodes"], "links": document["edges"]}
    return nx.node_link_graph(data)


@graphdb.get("/")
async def root():
    routes = []
    for route in graphdb.routes:
        routes.append(route.path)
    return routes


@graphdb.post("/graph/insert")
async def insert_graph(name: str, graph_data: dict):
    """Insert graph data into the database. 

    Use:
        Use the nx.node_link_data(graph) function to get the graph_data

    Args:
        name (str): Name of the graph
        graph_data (dict): NetworkX graph data

    Raises:
        HTTPException: If graph already exists

    Returns:
        dict: Insertion result {mongo_msg:inserted_id}
    """
    if graph_collection.find_one({"name": name}):
        raise HTTPException(status_code=409, detail="Graph already exists")

    # TODO: Add Validation for graph_data to
    # Make sure standardized to Gravis format in terms of themeing

    # serialize the graph
    ser_graph_data = prepare_graph_data(name, graph_data)

    # insert the graph into the database
    result = graph_collection.insert_one(ser_graph_data)
    return {"message": "Graph inserted successfully", "id": str(result.inserted_id)}


@graphdb.post("/graph/{name}")
async def create_graph(name: str):
    if graph_collection.find_one({"name": name}):
        raise HTTPException(status_code=400, detail="Graph already exists")

    empty_graph = nx.Graph()
    graph_data = serialize_graph(name, empty_graph)
    graph_collection.insert_one(graph_data)
    return {"message": "Graph created successfully"}


@graphdb.get("/graph/{name}")
async def read_graph(name: str):
    """Read graph data from the database.

    Use:
        Use the nx.node_link_graph(returned_data) function to get a NetworkX graph

    Args:
        name (str): Name of the graph

    Raises:
        HTTPException: If graph not found

    Returns:
        dict: NetworkX graph data
    """
    document = graph_collection.find_one({"name": name})
    if not document:
        raise HTTPException(status_code=404, detail="Graph not found")

    graph = deserialize_graph(document)
    return nx.node_link_data(graph)


@graphdb.get("/graphs")
async def list_graphs():
    documents = graph_collection.find()
    return [document["name"] for document in documents]


@graphdb.post("/graph/{name}/node")
async def create_node(name: str, node_id: str):
    result = graph_collection.find_one_and_update(
        {"name": name},
        {"$addToSet": {"nodes": {"id": node_id}}},
        return_document=ReturnDocument.AFTER,
    )
    if not result:
        raise HTTPException(status_code=404, detail="Graph not found")
    return {"message": "Node created successfully"}


@graphdb.post("/graph/{name}/edge")
async def create_edge(name: str, source: str, target: str):
    result = graph_collection.find_one_and_update(
        {"name": name},
        {"$addToSet": {"edges": {"source": source, "target": target}}},
        return_document=ReturnDocument.AFTER,
    )
    if not result:
        raise HTTPException(status_code=404, detail="Graph not found")
    return {"message": "Edge created successfully"}


@graphdb.delete("/graph/{name}/node")
async def delete_node(name: str, node_id: str):
    result = graph_collection.find_one_and_update(
        {"name": name},
        {"$pull": {"nodes": {"id": node_id}}},
        return_document=ReturnDocument.AFTER,
    )
    if not result:
        raise HTTPException(status_code=404, detail="Graph not found")
    return {"message": "Node deleted successfully"}


@graphdb.delete("/graph/{name}/edge")
async def delete_edge(name: str, source: str, target: str):
    result = graph_collection.find_one_and_update(
        {"name": name},
        {"$pull": {"edges": {"source": source, "target": target}}},
        return_document=ReturnDocument.AFTER,
    )
    if not result:
        raise HTTPException(status_code=404, detail="Graph not found")
    return {"message": "Edge deleted successfully"}


@graphdb.delete("/graph/{name}")
async def delete_graph(name: str):
    result = graph_collection.delete_one({"name": name})
    if not result.deleted_count:
        raise HTTPException(status_code=404, detail="Graph not found")
    return {"message": "Graph deleted successfully"}


# Run the FastAPI app
app = FastAPI()

# Add CORS middleware to the FastAPI app
app.add_middleware(
    CORSMiddleware,
    allow_origins="*",  # Allow specified origins or * for any
    allow_credentials=True,
    allow_methods=["*"],  # Allows all methods
    allow_headers=["*"],  # Allows all headers
)

app.include_router(graphdb) 
if __name__ == "__main__":
    import uvicorn 
    uvicorn.run(app, host="0.0.0.0", port=8000)

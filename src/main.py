from fastapi import FastAPI, HTTPException, APIRouter
from pymongo import MongoClient
from pymongo.collection import ReturnDocument
import networkx as nx


graphdb = APIRouter()

# Create MongoDB client instance and connect to the database
client = MongoClient("mongodb://root:example@localhost:27017/?authSource=admin")

db = client["graphbase"]
graph_collection = db["graph"]

# Ensure that there is an index on the 'name' field of the graph documents for efficient retrieval
graph_collection.create_index("name", unique=True)

# Utility function to serialize NetworkX graph to a structure suitable for MongoDB
def serialize_graph(name, graph):
    data = nx.node_link_data(graph)
    return {
        "name": name,
        "nodes": data['nodes'],
        "edges": data['links']
    }

# Utility function to deserialize MongoDB document to a NetworkX graph
def deserialize_graph(document):
    data = {
        "nodes": document['nodes'],
        "links": document['edges']
    }
    return nx.node_link_graph(data)


@graphdb.get("/")
async def root():
    routes = []
    for route in graphdb.routes:
        routes.append(route.path)
    return routes
    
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
    document = graph_collection.find_one({"name": name})
    if not document:
        raise HTTPException(status_code=404, detail="Graph not found")

    graph = deserialize_graph(document)
    return nx.node_link_data(graph)

@graphdb.get("/graphs")
async def list_graphs():
    documents = graph_collection.find()
    return [document['name'] for document in documents]

@graphdb.post("/graph/{name}/node")
async def create_node(name: str, node_id: str):
    result = graph_collection.find_one_and_update(
        {"name": name},
        {"$addToSet": {"nodes": {"id": node_id}}},
        return_document=ReturnDocument.AFTER
    )
    if not result:
        raise HTTPException(status_code=404, detail="Graph not found")
    return {"message": "Node created successfully"}

@graphdb.post("/graph/{name}/edge")
async def create_edge(name: str, source: str, target: str):
    result = graph_collection.find_one_and_update(
        {"name": name},
        {"$addToSet": {"edges": {"source": source, "target": target}}},
        return_document=ReturnDocument.AFTER
    )
    if not result:
        raise HTTPException(status_code=404, detail="Graph not found")
    return {"message": "Edge created successfully"}

@graphdb.delete("/graph/{name}/node")
async def delete_node(name: str, node_id: str):
    result = graph_collection.find_one_and_update(
        {"name": name},
        {"$pull": {"nodes": {"id": node_id}}},
        return_document=ReturnDocument.AFTER
    )
    if not result:
        raise HTTPException(status_code=404, detail="Graph not found")
    return {"message": "Node deleted successfully"}

@graphdb.delete("/graph/{name}/edge")
async def delete_edge(name: str, source: str, target: str):
    result = graph_collection.find_one_and_update(
        {"name": name},
        {"$pull": {"edges": {"source": source, "target": target}}},
        return_document=ReturnDocument.AFTER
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
if __name__ == "__main__":
    import uvicorn

    app = FastAPI()
    app.include_router(graphdb)

    uvicorn.run(app, host="0.0.0.0", port=8000)

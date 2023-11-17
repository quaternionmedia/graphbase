# Graphbase
Submodule fastapi router for networkx graph to mongodb


Add a .env file in the root directory with contents like:
`DB_PORT=27017
DB_USER=root
DB_PW=example`

If testing alone, run `docker compose up` from this directory with docker running to start a default mongodb

To install locally, `pip install -e .` from this directory

To add as a submodule to another project, run `git submodule add https://github.com/quaternionmedia/moe.git graphbase` from the project directory.

To test, run `pytest` from this directory.

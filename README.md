# Graphbase
Submodule fastapi router for networkx graph to mongodb


`MONGODB_URI` names the database, `mongodb://localhost:27017/` by default. Set it in the environment to use another; one with a login takes `mongodb://<user>:<password>@<host>:27017/?authSource=admin`.

If testing alone, run `docker compose up` from this directory with docker running to start a default mongodb. It asks for no login, and only this machine can reach it.

To install locally, `pip install -e .` from this directory

To add as a submodule to another project, run `git submodule add https://github.com/quaternionmedia/graphbase.git graphbase` from the project directory.

To test, run `pytest` from this directory, against an empty database.

## License

MIT. See [LICENSE](LICENSE).

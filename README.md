# Graphbase

A submodule fastapi router for networkx graph to mongodb api calls.

Can also be used during developemnt, for a simple and light database and api service.

Many options to choose how you use!

`MONGODB_URI` names the database, `mongodb://localhost:27017/` by default. Set it in the environment to use another; one with a login takes `mongodb://<user>:<password>@<host>:27017/?authSource=admin`.

The database and API that `docker compose` starts ask for no login, and only this machine can reach them.

<details>
<summary> <h2 style="display: inline-block;"> Run Fast API App and Database </summary>

To start a database and api app container that can be called in your project.

1. Open a bash terminal
2. Navigate to the 'graphbase' directory
3. Run docker compose

   ```
   docker compose up -d
   ```

To see the available API, go to the Swagger docs

<a>http://localhost:8000/docs</a>

</details>

<details>
<summary> <h2 style="display: inline-block;"> Run Database Alone </summary>

To start a database container that can be read/written to from your project.

1. Open a bash terminal
2. Navigate to the 'graphbase' directory
3. Run docker compose

   ```
   docker compose up mongodb -d
   ```

</details>

<details>
<summary> <h2 style="display: inline-block;"> Add Submodule to Project </summary>

To add Graphbase a submodule to your project;

1. Navigate to your project's directory
2. Run the below command

   ```
   git submodule add https://github.com/quaternionmedia/graphbase.git graphbase
   ```

</details>

<details>
<summary> <h2 style="display: inline-block;"> Install Locally </summary>
 
Graphbase can be installed locally to use as a py library in your project.

1. Navigate to the 'graphbase' directory
2. Run the below command

   ```
   pip install -e .
   ```

</details>

<details>
<summary> <h2 style="display: inline-block;"> Run Tests </summary>

1. Navigate to the 'graphbase' directory
2. Run the below command to install dependencies

   ```
   pip install .[test]
   ```

3. Run pytest command, against an empty database

   ```
   pytest
   ```

</details>

## License

MIT. See [LICENSE](LICENSE).

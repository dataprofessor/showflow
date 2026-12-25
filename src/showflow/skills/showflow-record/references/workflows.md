# Choose a path from the viewer's actual starting point

Use a real standalone terminal application for CLI commands by default. Use the integrated terminal only when showing code in desktop VS Code. Click the prompt before typing. After `streamlit run`, keep the successful startup and printed local URL visible. Open that URL in the browser, then show a four-finger swipe up into Mission Control, move the pointer to the browser preview, select it and expand it. Verify the running app. Never cut directly from the command to the app or invent a missing window. Use the `mission-control` transition with captured windows. If a surface is unavailable, report the gap.

- Repository to localhost. Show the repository and project folder. Read the README, manifest, supported runtime, paths and operating system. Choose clone or Download ZIP unless comparing alternatives. Show the actual download, extraction and resulting folder for ZIP. Navigate into the correct subdirectory and list files and assets. Create and activate the appropriate isolated environment, install dependencies, run the documented entry point, show successful output and the bound URL, open that exact address, interact and verify the result. Never guess a port or silently use a pre-running server.
- Python scripts need an interpreter, dependencies, execution and visible output. For GitHub setup only, stop at the requested milestone.
- Introduce notebooks from the top. Show the Jupyter kernel or Colab runtime, data access, imports and cells in dependency order. Verify outputs in a clean runtime when safe.
- For FastAPI show installation, server startup and an endpoint request with its response. For API clients configure credentials privately and verify the response without exposing tokens.
- For ML show dataset loading, preprocessing, training and evaluation. For saved models show a trusted artifact's location, loading, input schema and a checked prediction.
- For container tutorials explain image preparation, startup, port mapping and the reachable service. Showflow itself requires no Docker installation.
- For deployment verify locally, explain configuration without secrets, obtain authorization to deploy and verify the deployed URL.

If setup predates the lesson, disclose it. Condense familiar steps only when the learner can still reproduce the commands and checks.

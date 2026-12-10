> **AI authorship:** Created by OpenAI Codex. **Model:** the exact runtime model identifier was not exposed to the assistant.

# Reporting a vulnerability

Contact the maintainer privately using the email published on the [Fovea Lab organization profile](https://github.com/Fovea-Lab). Use the subject “SynthData security report”. Send the affected version, installation method, impact, and a minimal reproduction with synthetic inputs. Keep exploit details, credentials, sensitive imagery and private datasets out of public issues and pull requests.

The maintainer will confirm the affected versions, coordinate a fix and agree on a disclosure date with the reporter. Security fixes target the latest release line. Reporters can request acknowledgement or anonymity.

## Deployment boundary

Studio and the HTTP and MCP interfaces are designed for trusted local users. Bind the HTTP service to loopback. A caller with access to the service can use its shared run directory. The public gallery serves static examples. Keep the generation service and model directory private. Install ONNX models only from trusted sources and pin the model digest for reproducibility.

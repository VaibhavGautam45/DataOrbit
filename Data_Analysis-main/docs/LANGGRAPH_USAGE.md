# How LangGraph Is Used In DataOrbit

This document explains how **LangGraph** orchestrates DataOrbit's 9-agent analytics pipeline.

## Graph Architecture (`agent/graph.py`)

```text
                  START
                    |
                    v
          [ data_understanding ]
                    |
                    v
               [ planner ]
                    |
                    v
            [ data_quality ]
                    |
          (conditional fan-out)
            /       |       \
           v        v        v
     [statistics] [query] [visualization]   <-- parallel branches
            \       |       /
             v      v      v
               [ insight ]                  <-- fan-in merge
                    |
                    v
              [ validation ]
                    |
                    v
                [ report ]
                    |
                    v
                   END
```

## Shared Typed State (`agent/state.py`)

`AgentState` is a `TypedDict` passed through every node, using `Annotated[List[...], operator.add]` reducers for `execution_trace` and `node_errors` so parallel branches safely append observability timings and isolated errors without overwriting each other.

## Nodes (`agent/nodes/pipeline_nodes.py`)

| Node | Responsibility | Failure Isolation |
|---|---|---|
| `data_understanding` | Profiles schema, column roles, metrics, dimensions, time axes | Deterministic (`core/profiling.py`) |
| `planner` | Produces `AnalysisPlan` via LangChain structured output | Falls back to `fallback_analysis_plan()` |
| `data_quality` | Computes transparent quality score & confirmed/potential issues | Deterministic (`core/data_quality.py`) |
| `statistics` | Computes exact Pandas summary & grouped statistics | Isolated error recorded in `node_errors` |
| `query` | Executes zero-eval `StructuredQuerySpec` when routed | Isolated error recorded in `node_errors` |
| `visualization` | Renders question-relevant Matplotlib charts | Isolated error recorded in `node_errors` |
| `insight` | Generates numerically grounded findings & recommendations | Falls back to deterministic `InsightsBundle` |
| `validation` | Audits computed stats, charts, query, and insights before reporting | Deterministic (`run_validation_agent`) |
| `report` | Assembles 11-section `ReportPayload` & Markdown report | Falls back to deterministic summary paragraph |

## Conditional Routing & Streaming

- `route_analysis_branches()` reads `AnalysisPlan` flags (`needs_statistics`, `needs_query`, `needs_visualization`) and returns the exact list of parallel branches to invoke.
- `stream_analysis()` uses `compiled_graph.stream(..., stream_mode="updates")` and yields `(node_name, merged_state)` as each node completes so the Streamlit UI renders live progress and observability timings.

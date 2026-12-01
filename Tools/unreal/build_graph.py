"""Author the USCViterbi validation graph through the editor's PCG toolset."""
import json

import unreal


GRAPH = "/Game/USC/PCG/PCG_Val_AlongSpline"
CYLINDER = "/Engine/BasicShapes/Cylinder.Cylinder"
PLACE = "/PCGPrimitives/Primitives/Place/Place_OnSpline.Place_OnSpline"
SPAWN = "/PCGPrimitives/Primitives/Spawn/Spawn_Assets.Spawn_Assets"
TOOLSET = "PCGToolset.PCGToolset."


def selector(tag):
    return {
        "actorFilter": "AllWorldActors", "actorSelection": "ByTag",
        "actorSelectionTag": tag, "bSelectMultiple": True,
    }


EDGES = [
    ("InputSplines", "Out", "SamplePath", "PrimaryInput"),
    ("SpacingParameter", "Out", "SamplePath", "Spacing"),
    ("SamplePath", "Out", "ExcludeManualBounds", "Source"),
    ("ManualActorBounds", "Out", "ExcludeManualBounds", "Differences"),
    ("ExcludeManualBounds", "Out", "PillarTransform", "In"),
    ("PillarTransform", "Out", "SpawnPillars", "PrimaryInput"),
    ("PillarMeshesParameter", "Out", "SpawnPillars", "Assets"),
]

REQUIRED_NODES = {end for src, _, dst, _ in EDGES for end in (src, dst)}
DEFAULT_NODES = {"DefaultInputNode", "DefaultOutputNode"}


def validate_edges(structure):
    """ConnectNodePins may insert a data conversion. Verify the actual graph, including these hops."""
    present = {node["name"] for node in structure["nodes"]}
    if REQUIRED_NODES - present:
        raise RuntimeError(f"Missing nodes: {REQUIRED_NODES - present}")
    actual = {(e["srcNode"], e["srcPin"], e["destNode"], e["destPin"]) for e in structure["edges"]}
    matched = set()
    for src, outpin, dst, inpin in EDGES:
        pending = [(e, [e]) for e in actual if e[:2] == (src, outpin)]
        while pending:
            edge, path = pending.pop()
            if edge[2:] == (dst, inpin):
                matched.update(path)
                break
            if edge[2] not in REQUIRED_NODES | DEFAULT_NODES:
                pending.extend((e, path + [e]) for e in actual if e[0] == edge[2] and e not in path)
        else:
            raise RuntimeError(f"Missing PCG connection: {src}.{outpin} -> {dst}.{inpin}")
    used = {end for src, _, dst, _ in matched for end in (src, dst)}
    extras = {e for e in actual - matched if not {e[0], e[2]} <= DEFAULT_NODES}
    if extras or present - used - DEFAULT_NODES:
        raise RuntimeError(f"Unexpected graph edits: nodes={present-used-DEFAULT_NODES}, edges={extras}")


async def build(call_tool):
    graph = unreal.load_asset(GRAPH)
    if not isinstance(graph, unreal.PCGGraph):
        raise RuntimeError(f"Create and open the validation graph first: {GRAPH}")
    graph_ref = {"refPath": graph.get_path_name()}

    async def tool(name, **args):
        return await call_tool(TOOLSET + name, **args)

    before = await tool("GetGraphStructure", graph=graph_ref)
    originals = {node["name"] for node in before["nodes"]}
    if REQUIRED_NODES <= originals:
        validate_edges(before)
        return {"graph": GRAPH, "reused": True, "node_count": len(before["nodes"]), "edge_count": len(before["edges"])}
    unexpected = originals - REQUIRED_NODES - DEFAULT_NODES
    if unexpected:
        raise RuntimeError(f"Unrecognized nodes in the partial graph: {unexpected}")
    if not unreal.load_asset(CYLINDER):
        raise RuntimeError(f"Missing pillar mesh: {CYLINDER}")

    params = [
        {"name": "SpacingCm", "type": "Double", "description": "Distance along the input spline in centimeters.",
         "defaultValueJson": "1000"},
        {"name": "PillarMeshes", "type": "SoftObjectPath", "containerType": "Array",
         "description": "Static meshes available for each pillar.",
         "defaultValueJson": json.dumps([{"refPath": CYLINDER}])},
    ]
    if not originals - DEFAULT_NODES:
        await tool("SetGraphParams", graph=graph_ref, params=params)
    schema = await tool("GetGraphSchema", graph=graph_ref)
    parameters = {k.lower(): v for k, v in json.loads(schema["graphParamsSchema"]).items()}
    if parameters["spacingcm"]["default"] != 1000:
        raise RuntimeError("Graph spacing default was not stored")
    meshes = parameters["pillarmeshes"]
    if (meshes["items"]["title"] != "/Script/CoreUObject.Object"
            or CYLINDER not in json.dumps(meshes["default"])):
        raise RuntimeError(f"Graph mesh parameter was not stored as a typed asset array: {meshes}")

    nodes = {}
    async def add(name, node_type, title, settings, x, y, subgraph=False):
        if name in originals:
            existing = next(n for n in before["nodes"] if n["name"] == name)
            expected_type = "Subgraph(" + node_type.rsplit(".", 1)[-1] + ")" if subgraph else node_type
            if existing["nodeType"] != expected_type or existing["title"].casefold() != title.casefold():
                raise RuntimeError(f"Existing node differs from the validation fixture: {name}")
            nodes[name] = {"refPath": existing["path"]}
            return
        args = dict(graph=graph_ref, nodeName=name, nodeTitle=title, xPositionIdx=x, yPositionIdx=y,
                    jsonParams=json.dumps(settings))
        if subgraph:
            result = await tool("AddSubgraphNode", subGraphForNode={"refPath": node_type}, **args)
        else:
            result = await tool("AddNode", nativeNodeType=node_type, **args)
        if not result:
            raise RuntimeError(f"PCG toolset did not create {name}")
        nodes[name] = result

    await add("InputSplines", "Get Spline Data", "Validation splines",
              {"actorSelector": selector("USC.Val.Spline"), "bAlwaysRequeryActors": True}, 0, 0)
    await add("SpacingParameter", "Get Graph Parameter", "Spacing (cm)",
              {"propertyPath": "SpacingCm"}, 0, 220)
    await add("SamplePath", PLACE, "Sample along spline",
              {"spacing": 1000, "facing": "tangent", "fitToCurve": False}, 340, 0, True)
    await add("ManualActorBounds", "Get Actor Data", "Manual landmark bounds",
              {"actorSelector": selector("USC.Manual"), "mode": "GetSinglePoint",
               "bAlwaysRequeryActors": True}, 340, 240)
    # 先设模式，再设合并开关。UE 在写入整批属性前会检查 EditCondition。
    # AddNode 必须先设置 GetSinglePoint，之后才能用 UpdateNode 启用 bMergeSinglePointData。
    await tool("UpdateNode", node=nodes["ManualActorBounds"],
               jsonParams=json.dumps({"bMergeSinglePointData": True}))
    await add("ExcludeManualBounds", "Difference", "Exclude manual landmarks",
              {"mode": "Discrete", "densityFunction": "Binary"}, 700, 0)
    # The engine cylinder is 100 cm high and centered. An 80 cm lift grounds its base.
    await add("PillarTransform", "Transform Points", "Ground pillars and vary yaw",
              {"offsetMin": {"x": 0, "y": 0, "z": 80}, "offsetMax": {"x": 0, "y": 0, "z": 80},
               "rotationMin": {"pitch": 0, "yaw": -10, "roll": 0},
               "rotationMax": {"pitch": 0, "yaw": 10, "roll": 0},
               "scaleMin": {"x": 0.32, "y": 0.32, "z": 1.6},
               "scaleMax": {"x": 0.32, "y": 0.32, "z": 1.6},
               "bAbsoluteScale": True, "bUniformScale": False}, 1040, 0)
    await add("PillarMeshesParameter", "Get Graph Parameter", "Pillar meshes",
              {"propertyPath": "PillarMeshes"}, 1040, 250)
    await add("SpawnPillars", SPAWN, "Spawn pillar instances",
              {"uniformScale": False, "matchScaleToInputBounds": False}, 1410, 0, True)
    for source, output, dest, input_pin in EDGES:
        await tool("ConnectNodePins", fromNode=nodes[source], fromPinLabel=output,
                   toNode=nodes[dest], toPinLabel=input_pin)

    structure = await tool("GetGraphStructure", graph=graph_ref)
    validate_edges(structure)
    assets = unreal.get_editor_subsystem(unreal.EditorAssetSubsystem)
    if not assets.save_loaded_asset(graph, False):
        raise RuntimeError(f"Could not save {GRAPH}")
    return {"graph": GRAPH, "spacing_cm": 1000, "mesh": CYLINDER,
            "node_count": len(structure["nodes"]), "edge_count": len(structure["edges"])}

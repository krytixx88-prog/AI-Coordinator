from workspace import document_tree

def test_document_tree_is_hierarchical_and_never_approved(tmp_path):
    (tmp_path / "ROADMAP.md").write_text("# Roadmap\n## G1 Autonomie\n- Relais IA\n### G1.1 Test\n- À tester\n", encoding="utf-8")
    (tmp_path / "secret.md").write_text("# Secret", encoding="utf-8")
    result = document_tree(tmp_path, {"route": ["ROADMAP.md", "../secret.md"]})
    goal, = result["route"]                      # the file is a source, the objective is the node
    task, detail = goal["children"]
    assert goal["label"] == "G1 Autonomie" and detail["label"] == "G1.1 Test"
    assert task["label"] == "Relais IA"
    assert detail["children"][0]["label"] == "À tester"
    assert all(n["state"] == "Documenté, à confirmer" and not n["runs"] for n in (goal, task, detail, *detail["children"]))
    assert ("Sources", "ROADMAP.md:3") in task["lines"]
    assert "secret" not in str(result).lower()

def test_document_tree_preserves_no_project_state(tmp_path):
    assert document_tree(tmp_path, {}) == {}

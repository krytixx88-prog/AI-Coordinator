from workspace import document_tree

def test_document_tree_is_hierarchical_and_never_approved(tmp_path):
    (tmp_path / "ROADMAP.md").write_text("# Roadmap\n## G1 Autonomie\n- Relais IA\n### G1.1 Test\n- À tester\n", encoding="utf-8")
    (tmp_path / "secret.md").write_text("# Secret", encoding="utf-8")
    result = document_tree(tmp_path, {"route": ["ROADMAP.md", "../secret.md"]})
    doc, = result["route"]
    root, = doc["children"]
    goal, = root["children"]
    task, detail = goal["children"]
    assert task["label"] == "Relais IA"
    assert detail["children"][0]["label"] == "À tester"
    assert all(n["state"] == "Documenté, à confirmer" and not n["runs"] for n in (doc, root, goal, task, detail))
    assert task["lines"][1] == ("Sources", "ROADMAP.md:3")

def test_document_tree_preserves_no_project_state(tmp_path):
    assert document_tree(tmp_path, {}) == {}

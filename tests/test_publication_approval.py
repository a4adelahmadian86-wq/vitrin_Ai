from types import SimpleNamespace

from vitrin_ai import desktop


def test_explicit_approval_button_is_the_only_final_confirmation(monkeypatch):
    item = {
        "id": "approval-1",
        "status": "pending",
        "destination": "eitaayar:vitrin_Ai",
        "message": "متن کامل پست تأییدشده",
    }
    decisions = []
    publications = []

    class Store:
        def list_approvals(self):
            return [item]

        def decide_approval(self, approval_id, decision):
            decisions.append((approval_id, decision))
            item["status"] = decision

    class Window:
        destroyed = False

        def destroy(self):
            self.destroyed = True

    app = desktop.VitrinApp.__new__(desktop.VitrinApp)
    app.store = Store()
    app.root = object()
    app.refresh = lambda: None
    app._publish_approved_eitaayar = lambda approval_id: publications.append(approval_id)
    window = Window()

    def unexpected_second_confirmation(*args, **kwargs):
        raise AssertionError("A second confirmation dialog must not appear.")

    monkeypatch.setattr(desktop.messagebox, "askyesno", unexpected_second_confirmation)

    app._popup_decide("approval-1", "approved", window)

    assert decisions == [("approval-1", "approved")]
    assert publications == ["approval-1"]
    assert window.destroyed


def test_content_library_actions_stop_when_draft_save_fails():
    import ast
    import inspect
    import textwrap

    source = textwrap.dedent(inspect.getsource(desktop.VitrinApp.open_content_library))
    tree = ast.parse(source)
    nested = {
        node.name: node
        for node in ast.walk(tree)
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
    }

    save = nested["save_draft"]
    save_returns = {
        node.value.value
        for node in ast.walk(save)
        if isinstance(node, ast.Return)
        and isinstance(node.value, ast.Constant)
        and isinstance(node.value.value, bool)
    }
    assert save_returns == {True, False}

    for action_name in ("run_qa", "plan_schedule", "request_channel_publication"):
        action = nested[action_name]
        first = action.body[0]
        assert isinstance(first, ast.If)
        assert isinstance(first.test, ast.UnaryOp)
        assert isinstance(first.test.op, ast.Not)
        assert isinstance(first.test.operand, ast.Call)
        assert isinstance(first.test.operand.func, ast.Name)
        assert first.test.operand.func.id == "save_draft"
        assert isinstance(first.body[0], ast.Return)

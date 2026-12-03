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

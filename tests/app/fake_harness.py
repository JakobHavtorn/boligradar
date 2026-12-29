"""A harness that answers what the test wants."""

from decimal import Decimal

from boligradar.extraction.harness import Account, HarnessError, Reply, ignore


class FakeHarness:
    name = "fake"

    def __init__(self, *answers):
        self.answers = list(answers)
        self.questions = []
        self.models = []
        self.signed_in: Account | HarnessError = Account("Provider", "ea@example.com")
        self.cost: Decimal | None = Decimal("0.002")
        self.version = 1  # of the data that its tools give

    def account(self):
        if isinstance(self.signed_in, Exception):
            raise self.signed_in
        return self.signed_in

    def run(self, question, model, timeout=120, report=ignore):
        self.questions.append(question)
        self.models.append(model)
        answer = self.answers.pop(0)
        if callable(answer):
            answer = answer(question, report)
        if isinstance(answer, Exception):
            raise answer
        return Reply(answer, model, 1.0, self.cost)

"""A harness that answers what the test wants."""

from decimal import Decimal

from boligradar.app.reading.sign_ins import SignIn
from boligradar.app.storage.settings import ModelSettings
from boligradar.extraction.harness import Account, HarnessError, Reply, ignore


class FakeHarness:
    name = "fake"

    def __init__(self, *answers):
        self.answers = list(answers)
        self.questions = []
        self.asked = []
        self.signed_in: Account | HarnessError = Account("Provider", "ea@example.com")
        self.cost: Decimal | None = Decimal("0.002")
        self.version = 1  # of the data that its tools give

    def account(self):
        if isinstance(self.signed_in, Exception):
            raise self.signed_in
        return self.signed_in

    def models(self):
        return ("small", "large")

    def run(self, question, model, timeout=120, report=ignore):
        self.questions.append(question)
        self.asked.append(model)
        answer = self.answers.pop(0)
        if callable(answer):
            answer = answer(question, report)
        if isinstance(answer, Exception):
            raise answer
        return Reply(answer, model, 1.0, self.cost)


class FakeSignIns:
    """The first harness is the one of the settings."""

    def __init__(self, *harnesses):
        usual = ModelSettings()
        self._all = [
            SignIn(f"fake:{number}", one, usual.reading, usual.assistant)
            for number, one in enumerate(harnesses)
        ]

    def usual(self):
        return self._all[0]

    def of(self, sign_in):
        return next(one for one in self._all if one.id == sign_in)

    def all(self):
        return self._all

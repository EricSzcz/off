import factory
from factory.django import DjangoModelFactory

from apps.accounts.models import Account, CreditCard
from apps.categories.models import Category
from apps.transactions.models import Transaction
from apps.users.models import User


class UserFactory(DjangoModelFactory):
    class Meta:
        model = User
        skip_postgeneration_save = True

    email = factory.Sequence(lambda n: f"user{n}@example.com")
    password = factory.PostGenerationMethodCall("set_password", "password123")
    phone = factory.Faker("phone_number")
    currency = "BRL"
    timezone = "America/Sao_Paulo"

    @classmethod
    def _after_postgeneration(cls, instance, create, results=None):
        if create and results:
            instance.save(update_fields=["password"])


class AccountFactory(DjangoModelFactory):
    class Meta:
        model = Account

    user = factory.SubFactory(UserFactory)
    name = factory.Sequence(lambda n: f"Account {n}")
    bank_name = "Test Bank"
    type = Account.TYPE_CHECKING
    balance = "1000.00"
    color = "#4CAF50"
    is_active = True


class CreditCardFactory(DjangoModelFactory):
    class Meta:
        model = CreditCard

    user = factory.SubFactory(UserFactory)
    name = factory.Sequence(lambda n: f"Card {n}")
    last_four_digits = "1234"
    credit_limit = "5000.00"
    closing_day = 25
    due_day = 5
    color = "#2196F3"
    is_active = True


class CategoryFactory(DjangoModelFactory):
    class Meta:
        model = Category

    user = factory.SubFactory(UserFactory)
    name = factory.Sequence(lambda n: f"Category {n}")
    type = Category.TYPE_EXPENSE
    icon = "📦"
    color = "#9E9E9E"
    is_system = False


class SystemCategoryFactory(DjangoModelFactory):
    class Meta:
        model = Category

    user = None
    name = factory.Sequence(lambda n: f"System Category {n}")
    type = Category.TYPE_EXPENSE
    icon = "🏷️"
    color = "#607D8B"
    is_system = True


class TransactionFactory(DjangoModelFactory):
    class Meta:
        model = Transaction

    user = factory.SubFactory(UserFactory)
    description = factory.Sequence(lambda n: f"Transaction {n}")
    amount = "150.00"
    type = Transaction.TYPE_EXPENSE
    payment_method = Transaction.PM_PIX
    account = factory.SubFactory(AccountFactory, user=factory.SelfAttribute("..user"))
    date = factory.Faker("date_this_year")
    total_installments = 1

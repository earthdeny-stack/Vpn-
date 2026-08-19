from aiogram.fsm.state import State, StatesGroup


class Access(StatesGroup):
    password = State()


class Submission(StatesGroup):
    provider = State()


class AdminInvite(StatesGroup):
    delete = State()


class AdminClose(StatesGroup):
    trial_id = State()


class AdminAddSource(StatesGroup):
    source = State()

"""Just enough of discord.app_commands for the bot to import offline."""
import enum


class TranslationContextLocation(enum.Enum):
    command_name = 0
    command_description = 1
    group_name = 2
    group_description = 3
    parameter_name = 4
    parameter_description = 5
    choice_name = 6
    other = 7


class Translator:
    async def translate(self, string, locale, context):
        return None


class locale_str(str):
    @property
    def message(self):
        return str(self)


class AppCommandError(Exception): pass
class TransformerError(AppCommandError): pass
class CheckFailure(AppCommandError): pass


def describe(**kw):
    return lambda fn: fn

"""Exercise types. To add one, write its module and add it to AnyExercise."""

from app.exercises.fill_blank import FillBlank
from app.exercises.match_pairs import MatchPairs
from app.exercises.multiple_choice import MultipleChoice
from app.exercises.order_steps import OrderSteps
from app.exercises.true_false import TrueFalse

AnyExercise = MultipleChoice | TrueFalse | MatchPairs | FillBlank | OrderSteps

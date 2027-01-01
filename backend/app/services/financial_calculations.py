"""Pure Decimal operations. No database, HTTP or presentation dependencies."""
from decimal import Decimal, ROUND_HALF_UP, getcontext, localcontext


class Unavailable(ValueError):
    """Reason code for a calculation with unusable inputs."""


def require(value, previous=False, revenue=False):
    if value is None:
        raise Unavailable("missing_previous_value" if previous else "missing_current_value")
    if not isinstance(value, Decimal) or not value.is_finite():
        raise Unavailable("invalid_number")
    if revenue and value < 0:
        raise Unavailable("negative_revenue")
    return value


def precision(*values):
    # Allow for scale differences, cross products and recurring division.
    return max(getcontext().prec, 60, 4 * max(len(v.as_tuple().digits) + abs(v.as_tuple().exponent)
                           for v in values) + 12)


def change(current, previous, *, revenue=False):
    require(current, revenue=revenue)
    require(previous, previous=True, revenue=revenue)
    with localcontext() as ctx:
        ctx.prec = precision(current, previous)
        return current - previous


def growth(current, previous, *, revenue=False):
    delta = change(current, previous, revenue=revenue)
    if not previous:
        raise Unavailable("zero_denominator")
    if previous < 0:
        raise Unavailable("negative_profit_baseline")
    with localcontext() as ctx:
        ctx.prec = precision(current, previous)
        return delta * 100 / previous


def margin(profit, revenue):
    require(profit)
    require(revenue, revenue=True)
    if not revenue:
        raise Unavailable("zero_denominator")
    with localcontext() as ctx:
        ctx.prec = precision(profit, revenue)
        return profit * 100 / revenue


def margin_change(profit, revenue, prior_profit, prior_revenue):
    require(profit)
    require(revenue, revenue=True)
    require(prior_profit, previous=True)
    require(prior_revenue, previous=True, revenue=True)
    if not revenue or not prior_revenue:
        raise Unavailable("zero_denominator")
    with localcontext() as ctx:
        ctx.prec = precision(profit, revenue, prior_profit, prior_revenue)
        # Subtract the ratios over a common denominator before the only division.
        return (profit * prior_revenue - prior_profit * revenue) * 100 / (revenue * prior_revenue)


def display(value):
    with localcontext() as ctx:
        ctx.prec = precision(value)
        rounded = value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        return format(rounded if rounded else abs(rounded), "f")

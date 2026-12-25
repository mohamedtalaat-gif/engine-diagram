"""The form of a request."""


def validate(request):
    if not isinstance(request, str):
        raise ValueError('a request is text')
    return request

"""Data shared by the Oracle coordinator and the Windows learning worker."""

REVISION = '6868817518876de8fd170c6a8354daca273b6191'
ARCHIVE_SHA256 = '508b3bf5e457f70c961ff340a4d14d02f9b0395e69cdce75ee0f9389f4ceec37'
WORKER = 'uri-windows'
JOB_TYPE = 'controlled_learning'
FLAGS = ('fixed-decimal', 'json-only', 'signed-amounts')
MAX_CALLS = 13
TOKEN_BUDGET = 24_576
RUNS = ('train', 'verify')


def valid_flags(value):
    return (isinstance(value, list) and len(value) <= len(FLAGS)
            and all(isinstance(flag, str) and flag in FLAGS for flag in value)
            and len(value) == len(set(value)))


def valid_scores(value):
    return (isinstance(value, list) and len(value) == 2
            and all(type(score) is int and 0 <= score <= 3 for score in value))

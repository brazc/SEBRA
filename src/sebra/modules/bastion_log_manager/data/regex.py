import re

LOG_PATTERNS = re.compile(
    rb"^(?:"
    rb"You have gained [\d.,\,,\x20]+ points from [^.]+\.$"
    rb"|[^.]+ eliminated\. Score decreased by [\d.,\,,\x20]+\.$"
    rb"|The Eternal Bastion defenders have withdrawn in preparation of Pashid's assault\.$"
    rb"|Grand Commander Pashid has arrived with the Guard to assault the fortress\.$"
    rb"|[^.]+ is attacking the Bastion's gates\.$"
    rb"|[^\s]+ has acquired \[item:[\d]+\]\.$"
    rb"|[^\s]+ have acquired ([\d]+)? \[item:[\d]+;ver[\d];;;;\]\(s\)\.$"
    rb")$"
)

START_PATTERN = re.compile(
    rb"^(?:"
    rb"You have gained 24[.,\,,\x20]?000 points from Grand Commander Pashid\.$"
    rb"|[^.]+ eliminated\. Score decreased by 100[.,\,,\x20]000\.$"
    rb")$"
)

END_MARKER = b"Welcome to The Eternal Bastion."
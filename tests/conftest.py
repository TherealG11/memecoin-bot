import os

# Die X-Nachtpause (23-08 Uhr CH) darf Tests nicht von der Uhrzeit abhängig machen; test_nacht_pause setzt sie selbst.
os.environ["NACHT_VON"] = "aus"

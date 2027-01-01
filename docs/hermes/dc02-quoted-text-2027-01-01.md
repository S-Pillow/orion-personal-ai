# A quoted passage was not found, 2027-01-01

**Symptom.** Steven asked who said a passage, typed word for word in quotation marks. Orion reported no matching note and guessed a wrong author. After a hint naming the folder, it found the note.

**What was reproduced.** With synthetic notes and native iai 3.3.0, one copy of the passage is found. When two notes hold the same text, iai ranks it first, the injector drops it because it is not in exactly one note, and a weaker, unrelated note is supplied instead. In a second case, one word inside the quotation ("today") matched a note's title and only that note was supplied. Which of these happened on the PC is not known: the notes there were not read.

**Change** (`orion-vault-recall-injector` 0.5.2):

1. Text of four or more words in double quotation marks is searched for word for word in the current notes, whatever iai answers. Capitals, punctuation, line breaks and curly apostrophes do not matter. Up to three notes are supplied, with a count of any others that hold the same text.
2. A one-word note title inside the quotation no longer counts as naming that note.
3. For ordinary questions, text found in two or three notes is supplied from all of them. In four or more it is still left out, as before, but weaker notes no longer take its place.

**Limits.** A passage remembered slightly wrong is not an exact match and still depends on iai. Single quotation marks are not recognised, because they look like apostrophes.

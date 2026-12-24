# Voice commands

Generated from `src/robodog/voice/commands.py` (`just voice-sheet`); a test keeps it
in sync. Say any phrase on the right. Stop phrases work at any time, even without the
wake word and even mid-sentence. Walks are short (at most 3 s).

Say walking and turning commands **on their own** ("come here", not "can you come
here please"): to keep chatter from moving the dog, those need a clean phrase.
Tricks are more forgiving ("please sit down" works).

| The dog does | You say |
|---|---|
| stop | "stop", "shut up", "be quiet", "quiet", "hush", "stay", "freeze", "no", "wait", "leave it", "drop it" |
| sit_down | "sit", "sit down" |
| get_down | "lie down", "lay down", "down", "get down", "play dead", "go to sleep", "sleep", "bed time", "go to bed", "good night", "take a nap", "rest", "relax", "bad boy", "bad girl" |
| urinate | "pee", "go pee", "potty", "go potty", "do your business", "lift your leg" |
| greet | "hello", "hi", "say hi", "say hello", "wave", "shake", "paw", "give me your paw", "give me paw", "high five", "give me five", "good morning", "goodbye", "bye bye" |
| dance | "dance", "boogie" |
| handstand | "hand stand", "do a hand stand" |
| push_up | "push up", "push ups", "do push ups", "exercise", "stretch" |
| swim | "swim", "go swimming", "swimming" |
| kungfu | "kung fu", "karate", "fight", "attack" |
| patrol | "patrol", "guard", "keep watch", "protect", "go for a walk" |
| coquetry | "roll over", "belly rub", "act cute", "be cute", "give me a kiss" |
| blessing | "beg", "sit pretty", "say please", "pretty please", "pray", "treat", "want a treat", "are you hungry", "dinner time" |
| music | "sing", "sing a song", "music", "play music" |
| ai | "speak", "talk to me" |
| study | "study", "teach me", "lesson", "school" |
| light | "lights", "light", "lights on", "lights off" |
| wiggle | "shake buttocks", "shake your buttocks", "shake your butt", "shake your bottom", "wiggle", "wag your tail" |
| happy | "good boy", "good girl", "who's a good boy", "well done", "celebrate" |
| fetch | "fetch", "go fetch" |
| forward 2s | "come here", "come", "come on", "here boy", "here girl", "forward", "go", "walk", "let's go", "heel", "follow me" |
| backward 1.5s | "back up", "back", "go back", "backwards", "go away" |
| turn_left 1s | "turn left", "left" |
| turn_right 1s | "turn right", "right" |
| turn_left 2s | "turn around" |
| turn_left 3s | "spin", "spin around", "chase your tail" |
| demo show (tricks only) | "show off", "do your tricks", "show me what you can do" |

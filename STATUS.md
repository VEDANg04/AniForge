# Status

Updated 29 December 2026. Words used here: **works** (run for real), **failed**, **untested**.

## The installers and the website, Mac side, 29 December

Until now AniForge ran only from its source. Now there are installers for both kinds of Mac and for Linux, and a website that leads to them. The owner brings the installer for Windows.

| Item | Result |
|---|---|
| What is inside | The tracked files of the program, Python, the packages and the parts of Qt in use. Blender is installed separately. `tools/app_files.py` collects this for every system, `pack_mac.py` and `pack_linux.py` make the installers out of it |
| Who builds them | GitHub, with `.github/workflows/installers.yml`, on a computer of the same kind. It then installs each one on a fresh computer, opens every screen, draws Afterglow with Blender and plays it. A tag puts the installers into the draft of a release |
| Mac with Apple silicon | 48 MB. Installed on a fresh Mac of GitHub with macOS 26: the window opens, every screen works, and Afterglow is drawn with Blender 5.3.1 and played |
| Mac with an Intel processor | 53 MB. On an Intel Mac of GitHub with macOS 15 the window opens and every screen works. The graphics of that Mac are not enough for Blender, so the film was drawn by the same app and the Intel version of Blender 4.5.18 on a Mac with Apple silicon, through Rosetta. **Untested:** a film on a real Intel Mac |
| Blender on an Intel Mac | Blender 5 has no version for it, 4.5 LTS is the last one. So the renderer runs in both. `aniforge/blender/compat.py` holds everything that is different. The project's Blender tests pass with 4.5.18 on a Mac, all 53 that also pass with 5.3.1. 188 pictures of eight test scenes differ between the two versions by less than one step of 255 on average. With 5.3 every picture stays as it was |
| Linux | An AppImage, a single file of 91 MB. The window opens on Ubuntu 22.04, 24.04 and 26.04, Debian 12 and 13, Fedora 43, Arch, openSUSE Tumbleweed and Rocky Linux 9. On Ubuntu a film was drawn with Blender 5.3.1, without a graphics card. **Untested:** a real desktop with a graphics card, and the microphone |
| Finding Blender on Linux | Blender from blender.org is a folder there. AniForge looks for the newest one in the home folder, in Downloads, in Applications and in `/opt`. The settings keep only what somebody chose, so a Blender that is installed later is still found |
| A Blender that is too old | The renderer says which version it is and which one is needed. Many Linux systems bring such an old one |
| Where it writes | The key, the settings and the optional Sculta program are in `~/Library/Application Support/AniForge` or `~/.local/share/AniForge`, the projects in `~/AniForge` as before. The variable `ANIFORGE_HOME` says where, and only the installed app sets it |
| Which Macs | macOS 14.4 or later, because Qt 6.12 asks for it. Tried with macOS 15, 26 and 27. **Untested** with 14 |
| The first start of a download | macOS stops it, because nobody has paid Apple for a certificate. The page and the window of the disk image say what to do. With a Developer ID certificate in `SIGNER` and a notarized disk image the step goes away |
| Private things | The tools search everything they pack for the key, the names of the preview model and the home folder, and stop if they find one. GitHub does not know these words, so the finished files were searched on the Mac before they were published |
| Licences | The licences of Qt, FFmpeg, Python and all packages are inside every app. **The package `sarvamai` names no licence.** Somebody has to ask Sarvam whether it may be passed on |
| The website | Online since 29 December at [aniforge-app.vercel.app](https://aniforge-app.vercel.app). It is hosted on Vercel and not in this repository, on the owner's word. Its films, faces and the icon were drawn with AniForge. They have no sound, so no clip of the preview voice model is published |
| Where the installers lie | In a GitHub release, on the owner's word. On the network of the owner, connections to the addresses of `vercel.app` die about every four and a half minutes, and two of four downloads from there stopped halfway. GitHub did not stop once in the same minutes |

## Film quality, stage 7: faces and eyes, Mac side, 28 and 29 December

Until now a face had ten shapes, always the same on both sides, and was mostly empty. In the kite film the boy said "You are completely mad!" without any expression, and the eyes of everybody looked straight ahead. Now the director says in words what everybody feels and when it changes, and the eyes look at what matters. **A model writes only these words. The faces are made by hand, and their numbers never come from a model.**

| Item | Result |
|---|---|
| Feelings | 33 words, from `tender` and `smirk` to `holding_tears` and `grief`. Left and right differ where they do in a real face. With them come nine signs, such as `blush`, `sweat`, `tears`, `shaking_eyes` or `shadowed`, and six from comics, such as `dot_eyes`, `star_eyes` or `huge_mouth`. The comic ones never appear in the big moment, or while somebody grieves or is in fear for their life |
| A feeling that changes | "Worried, then relieved" inside one shot. It comes just before somebody acts because of it, and a moment after somebody else has done something. Every feeling can be seen for at least 0.9 seconds. It goes on over the cuts, and fades into a milder one in the next shot. Whoever only listens feels something, too |
| Eyes | They go to whoever speaks, to the hand that does something, to the blow, or to the kite that flies away. They rest there for a second or two, glance somewhere else and come back. Shy people look aside, sad ones down, and frightened ones find no rest. Many of the jumps come with a blink. This is planned for the whole action before anything is drawn, so a cut does not disturb it |
| Faces are drawn for the camera | From the side a face had hardly an eye, and an open mouth looked like a wound. Now eye and mouth slide round the head after the camera, as in drawn films, so two people who face each other both have a face |
| Close-ups of eyes | The camera looked for the eyes 2 to 4 cm too high, so they stood at the lower edge of their own picture. Now they are in the middle |
| Soft faces | Jaw and cheeks of the head move with the mouth. Red cheeks and the shadow over the eyes are paint of the skin, so they go round the head and stand in the same light |
| An embrace, and two who laugh | Two heads went through each other. Now one looks over a shoulder and the smaller one lays the cheek on the chest, and two who laugh keep their distance |
| A strong feeling is seen from near | The director asks for it, and the app adds a picture where one is missing. In the five films that the blind viewer has seen, 45 of 81 feelings can be read from near, and only 35 without the app's help |
| Quick drawings | They notice a new fault: the face of somebody with a strong feeling is turned away. In the seven films 12 of 107 pictures were weak, and 11 of them were corrected |
| In the app | **Shots** has a new part, **Faces**: what everybody feels in this picture, and what is drawn on top of it. A change counts for all pictures of the same action, and is one step for undo. "Ask Sarvam for a change" knows the feelings as well |
| The blind viewer is asked what people feel | It sees the films without sound and without the script. Feelings understood, average of three answers: kite 69 % (stage 6: 50), duel 73 (54), football 67 (66), station 85 (84), guitar 71 (56). Three answers about the same film differ by up to 20 points. The new film got 62 %. It still takes the old man who laughs on his back for somebody in pain |
| A new idea, typed into the app window by a script that presses the app's own buttons | Works: a boy steals the last jalebi in his grandmother's kitchen, with two lines in Hindi. It is funny and then tender, so it uses nearly all of the new things: eyes like stars, a shout with a huge mouth, a drop of sweat, a deadly stare in the shadow, tears in her arms, and laughing together. **The first try showed ten mistakes that no known film had shown.** Eight are fixed, see below. The other two are the first ones under "Still weak" |
| Words in an Indian script | If the idea has a line in quotation marks in the language of the character, such as Hindi or Marathi, exactly this line is said. Before, it was translated to English and back, and one try lost both lines |
| Tests | 744 without Blender and 52 with it, all passed on the final code |
| Broken on purpose | 50 faults were put into the new code one after the other: 33 in plain Python and 17 in the drawing. The tests notice all of them |
| Old films | 20 pictures of five shots from four older films, drawn with this code and with the one before: the same pixel by pixel. A film in which nobody says what people feel keeps its faces, also if one shot is directed again |
| Drawing time | With the quick drawings, and nothing else running: 0.37 seconds for a picture of the new film, and 0.57 for the heaviest one, the frozen lake (stage 6: 0.58). The limit that the owners agreed on is 0.56, so **the frozen lake is still just above it**. The other six films were drawn two at a time, so their times say nothing |
| Cost | 17.3 credits for the whole stage. A new film costs 1 to 2 credits, with its place and its characters. The owner has set no limit for the credits any more, and the limit of 700 in the app stays |

**Found by looking at the pictures, and fixed:** The white of wide eyes and a large mouth sank into the round head. A shout came out below the chin, because the size of the mouth was counted twice. Snow, breath and petals flew in front of the eyes in close-ups. The light behind somebody turned whole locks of black hair white. The head of somebody who is out of breath left the picture, and after an overhead kick the picture was empty. While two people held each other, their eyes wandered about.

**Found with the new idea, and fixed:** Whoever came in walked through a wall, so the kitchen had none. The sweet that the boy picked up and ate still lay on the floor, because the place had one as well. While he ate, it floated between his hands. Stars shone on shut eyes. The shadow over the eyes looked like a blindfold. The hair hid the drop of sweat. In a true profile an open mouth looked like a wound. Two who laughed put their heads into each other.

**Still weak:** Old people look young, because a design has no word for age. The grandmother winks, but nobody sees it, because the boy's head is in front of her. Creatures, imported characters and those of the character maker have only the nearest of the ten older faces, but their eyes move. People with narrow eyes show less than others. A thing that somebody picks up is not in the pictures before that. The local director does not use the new faces yet.

**Changed in `aniforge/shared/`:** the optional field `faces` of a shot, the new file `face.py` with the words, and the fault `unread`. [CONTRACT.md](aniforge/shared/CONTRACT.md) describes them. A film without the field is read and drawn as before. **This needs the yes of both owners before it is merged,** and a new film needs this version on both computers.

**Untested:** Windows. Full quality for a whole film. No owner has seen these films yet.

## Voices without words: laughing, crying, gasping, Mac side, 28 December

Until now nobody who laughed in a picture made a sound. The mix put a short breath noise under a laugh and a drop under tears, because the app had nothing that sounds like a person. Now whoever laughs, cries, gasps, sighs, shouts, pants, shivers, cheers, sniffs, groans or is hit is heard, for as long as they act it.

| Item | Result |
|---|---|
| Where the sounds come from | From this computer: a model of vocal cords, breath and throat in numbers (`aniforge/shared/vocal.py`). No recording, no licence, no request, no credits. Films without spoken lines have them as well |
| Why no model makes them | Of the models in use none can hear or make sound: the model list of Sarvam has no audio input or output for any of them. Only the voice models can, so both were tried with 28 short clips of laughing, crying and shouting. Their laughs got at most 0.36 in the test below, and their crying was heard as humming, a dog or a sigh |
| Whose voice | As high as the voice that speaks the calm lines of this character, or as fits the body: woman, man, girl, boy, giant. Animals whimper, yip and bark |
| When | A laugh follows the mouth in the picture, 5.6 times in a second. Nobody laughs into their own line. A laugh that is shown twice is heard once. A blow that is blocked or misses hurts nobody |
| Cues in a line | `[laugh]` and `[cough]` are new sounds. `[cry]`, `[gasp]`, `[sigh]`, `[scream]`, `[pant]`, `[shiver]`, `[sniffle]`, `[groan]` and `[cheer]` are new, also as `(sighs)` or `*sobbing*`. If a script wants a laugh in a line and the voice model cannot do it, as with Flash, the app adds one before the words. It was simply missing before. Works with a real line of The Last Gate: first laughter (0.84 in a window of 1 second), then the right words, and it fits into its shot |
| In the app | **Sound effects…** has a group **Voice** with eleven of these sounds |
| Old films | The app says that the film is older than the last change, and makes only the sound again. Works in the app window: 0 of 747 pictures were drawn again, in 33 seconds |

**How this was checked. Nobody has listened to it yet.** The sound recogniser of macOS knows 300 sounds and works offline. For real laughs, eight recordings that come with iMovie, it says "laughter" with 0.81 to 0.89 of 1. The same recogniser, with the same window of 3 seconds, heard this:

| Sound | Before | Now, average of four voices |
|---|---|---|
| Laugh | whoosh 0.36 | laughter 0.69, happy 0.74, soft 0.60, proud 0.40 |
| Cry | synthesizer 0.33 | crying 0.71 |
| Sigh | whoosh 0.45 | sigh 0.79 |
| Shout | whoosh 0.45 | screaming 0.89 |
| Out of breath | whoosh 0.36 | gasp 0.95, breathing 0.93 |
| Cough, as a cue in a line | door 0.13 | cough 0.69 |
| Gasp | whoosh 0.36 | breathing 0.54, gasp 0.41 |
| Cheer | telephone 0.74 | shout 0.46 |
| Shiver | glasses 0.90 | breathing 0.40, gasp 0.39, sneeze 0.47 |

The seven films of stage 6 were mixed again in copies, with steps, wind, rain and echo. There, with a window of 1.5 seconds, the laughs of three films got 0.83, 0.86 and 0.93 (before: artillery or wind), the crying in the rain got 0.93, and a cheer is heard as a scream and then as laughter. No picture was drawn again. In the kite film mouth and laugh agree within 20 thousandths of a second, half a picture. Saaras, which only writes down speech, wrote "आह!" for the cry of pain, "ओह।" for the groan and "ये!" for the cheer.

**Tests:** 714 without Blender and 51 with it, all passed. Twelve faults were put into the code on purpose, and the new tests notice all of them. **Cost:** 0.43 credits, and 230 characters of the private voice model, whose price is unknown.

**Changed in `aniforge/shared/`:** the new file `vocal.py`, eleven names in `sfx.py`, more cues in `cues.py`, and the sound version is 3. A job needs no new field. Both computers need this version, and a board of the local director needs a new mix before production.

**Still weak:** Large animals do not roar well, and the slow, proud laugh is the least clear one. In the local director a beat such as "Ira laughs" is heard, but the face only smiles.

**Untested:** everything by ear, also how it fits the drawings. Windows. A new script with the new cues.

## Stage 6 together with the local director's fights and character work, Mac side, 28 December

`main` (`5b5266c`) is merged into the branch `stage6-direction`. Both sides keep their features.

| Item | Result |
|---|---|
| Tests | 635 without Blender and 51 with it, all passed on the merged code |
| Pictures | Five shots, 329 pictures. Two older shots are the same as with `main`, and three shots of stage 6 the same as before the merge, pixel by pixel |
| Where both meet | Broken ground, falls and dust follow slow motion in picture and sound |

**Untested:** Windows with the merged code, and slow motion together with broken ground in a real film.

## Film quality, stage 6: direction, Mac side, 28 December

Until now every shot was filmed with the same force. An extreme lens, a black-and-white flash or a shaking camera could come anywhere, and nobody looked at a picture before the whole film was drawn. Now a film has an arc, its big moment gets the strongest pictures, and weak pictures are found and corrected before the film is drawn. **No picture leaves the computer for this, and no model is asked.**

| Item | Result |
|---|---|
| The tension of a film | The director says with one word how much is at stake in each shot: `calm`, `rising`, `peak` or `release`. A model likes to make everything big, so the app makes one wave of these words, with one or two big moments. In the tests 1,000 random answers all became such a wave |
| The big moment | The film holds its breath for a second, on the eyes or on a hand. Then it shows the action from head to foot, the blow or the jump from a daring place in slow motion, and stays with what it has done. If nobody fights or jumps, the moment gets quiet instead: both people, the hand that touches, then a face for a long time. Extreme lenses, strong tilts, flashes, shaking and colours of their own are kept for it. Two heartbeats are heard before it |
| Slow motion | Bodies, hair, cloth, rain and sparks slow down together. The camera and the voices do not. Picture and sound ask the same function, so a blow is heard on its picture |
| Quick drawings first | Three small drawings of each shot. The app measures 12 things in them, for example whether a face is hidden or seen from behind, whether half of somebody stands at the edge, or whether an actor can be told from what is behind. For a weak shot it tries up to 30 other words for camera, light and effects, and draws the best three. In the seven films below 15 of 96 pictures were weak, and 13 of them were corrected. Every correction was looked at |
| What it never changes | A camera, a light or an effect that somebody has chosen by hand, a film that somebody has seen already, an approved episode, and films from before this stage |
| In the app | The film strip shows the tension as a curve with a spark at the big moment. **Shots** says in a sentence what happens in a picture, what was weak in it and that it was corrected, and **Film it as it was** takes that back. All corrections of a film are one step for undo, and Export names the corrected shots. If the quick drawings fail, the film is drawn anyway |
| "Ask Sarvam for a change" with the real model | Works. "Make this the big moment of the film. Time stands still while they hold each other" gave the embrace light from behind, colours like a dream and floating sparks, and changed nothing else, in 4 seconds for 0.2 credits |
| A new idea, typed into the app window | Works: the wind tears a kite out of the hands of a girl on a roof, she runs after it, leaps and catches it. **The first try was nonsense.** There was no word for losing something, so she ran after a kite that she had in her hands. The kite of the model was good, but it was refused because of its long tail, and a brown box took its place. Now there are the actions `lose`, `jump_catch` and a `catch` out of the air, things that are held up like a picture, and a large object is made smaller instead of refused. In the second try the model used all of it by itself |
| Six known ideas | Directed again, four of them with new answers of the model and two with the saved ones. Every picture of all seven films was looked at |
| The blind viewer | Events understood: football 72, duel 62, kite 55 %. Stage 5 had: football 71, duel 50 %. **It found three mistakes again.** The football film had 39 % at first, because the girl cheered so far away that nobody saw it. The kite film had 45 %, because nobody saw the girl laugh, and she let the kite sink when she looked up. The other four films were not shown to it, to save credits |
| Every action with five bodies, in the real Blender | No problem in 16,601 frames each for a woman, a child, a robot and a figure from the character maker, and in 2,726 for a fox. New: what is lost falls down or flies away, what is thrown up is caught, and nothing jumps on its way |
| Any answer of the model | 3,800 random directions became films that pass the checks. The search found four mistakes on the way, for example a cut that went back in time |
| Tests | 565 without Blender and 42 with it, all passed |
| Old films | Six shots of films of the stages 2 and 5, 445 pictures, drawn again with this code and with that of `main`: five shots are the same pixel by pixel, the sixth differs by at most 2 of 255 |
| Drawing time, the quick drawings included, nothing else running | 0.33 to 0.58 seconds for a picture, 0.45 on average. The quick drawings are 24 to 63 seconds of a film. The limit that the owners agreed on is 0.56. Six films are below it, **the frozen lake is above it** |
| Cost | The words of a film, from the idea to script and voices, cost 0.95 credits now, because the rules for the director are longer. This stage used 4.4 credits. 91.6 of the 100 credits for all stages are used, **so about 8 new ideas are left for stage 7, and not 10** |

**Found by looking at the films, and fixed:** While the boy played his guitar, the camera stood at his side and saw only the edge of it. After the embrace there was no time for the face of the fox. A girl who had run away from somebody stood beside him again in the next picture, and before she ran she first turned round. The breath of a freezing girl was a cloud in front of her face. One correction filmed the fox from right below its chin. A bow that only a far picture showed looked as if somebody picked something up. The tail of the kite counted as a wall, so the great leap was filmed from behind.

**Still weak:** The quick drawings only measure. A picture can pass all of it and still be dull. For a fox in empty snow and for one picture of the duel nothing better was found. Whatever hangs from an object, such as the tail of the kite, is stiff. Somebody who holds a thing with both hands does not let go of it to take the hand of somebody else. A shot that becomes the big moment by a wish keeps the pictures that the model has written for it. The blind viewer still does not recognise the sweep of the legs, and takes slow motion for floating.

**Changed in `aniforge/shared/`, all of it optional:** the field `tension` of a shot, the wishes `slow` and `loose` of an action, the two actions `lose` and `jump_catch`, `sheet` as a way to hold an object, the field `leave` of a job, and the command `--check` with its event `checked`. [CONTRACT.md](aniforge/shared/CONTRACT.md) describes them. A film without them is read and drawn as before. A new film needs this version on both computers.

**Untested:** Windows. The sound of slow motion and the heartbeats, by ear. Films in Hindi and Marathi with the new direction. Full quality for a whole film. No owner has seen these films yet.

## Stages 3 to 5 together with the sound effects and the motion review, Mac side, 28 December

`main` (`484512d`) is merged into the branch `stage3-camera`. Both sides keep their features.

| Item | Result |
|---|---|
| Tests | 512 without Blender and 41 with it, all passed on the merged code |
| Pictures of stage 5 | 82 pictures of three shots, drawn before and after the merge. Two shots are equal, the third differs by at most 5 of 255 in a few pixels, as much as two runs of the same code |
| Pictures of the local director | 158 pictures of a catch and a pinned jewel, before and after the merge: at most 1 of 255 different |
| Sound of the six stage 5 films | Mixed with the new sound effects without an error. **Nobody has listened to them yet**, and the finished films still have their old sound |
| New rules where both meet | An action that is shown again makes no second step, cloth or impact sound. A cue that somebody chose is always heard. If a cut between two pictures of one action moves, or one of them is deleted, chosen cues keep their moment |

**Untested:** Windows with the merged code. The picture version of `main` is newer, so older projects draw their pictures again.

## Film quality, stage 5: light, lens, effects and close-ups, Mac side, 28 December

Until now the actors were lit as by day in every place, everything in a picture was equally sharp, and nothing flew but rain and grey dust. Now the place gives the actors its light, the camera has a lens, and a model says in words what is in the air of this film, where its light turns, and what bursts, glows or trails at its big moments. **It never writes a number of a particle or a lamp.**

| Item | Result |
|---|---|
| The actors stand in the light of their place | The colour of the sun and of the shadow, a second darker tone where a body turns right away from the light, two lamps or flames near them, and a bright edge on the side of the strongest light. Skin has a warmer shade than cloth. Works for designed, made and imported characters, for robots and animals |
| What a shot can want | Light from behind, from one side, from below, even, or only a silhouette. Nine moods of the colours, from `warm` to `black_white`. A focus that goes from one face to the other, to what the hand holds, or into the distance. A mood that the place has already is left out, so that the few other shots stand out. Behind black shapes the sun or the moon comes as large as in drawn films |
| Lens | Soft in front and behind, as much as fits the size of the picture. Everybody who is seen stays sharp. If a blade comes at the audience, the whole shot has less blur |
| Effects that are made for one film | 18 shapes from a petal to a flash of lightning, 8 ways to move, 10 places where they belong, any two colours. All 1,440 combinations are built in Blender in the tests, and a render that was stopped goes on with the same picture. What was invented is seen at least once, also if the model has only filmed a face |
| The air of a place | Falling snow, petals, dust in the light, moths, mist. Sunbeams fall between trees and through haze |
| By itself | Breath in the cold, snow or water under fast feet, soft dust where somebody comes down, the path of a blade in the air |
| Shots of a ball | A foot that meets a ball counts as a blow: impact frame, a shaking camera, and three pictures of it instead of one |
| In the app | **Shots** has three choices for light, colours and focus of each picture, and lists the effects that were made for this film, each with **Remove**. The **Place** panel lists what is in the air. All of it can be undone. If a cut is moved, an effect stays at its moment |
| "Ask Sarvam for a change" with the real model | Works. "Red embers rise around her, and the picture looks like an old memory" and "Light him from below, as if by a fire, and blur everything around him" did exactly that, in 2 seconds for 0.17 credits each |
| Five known scenes and one that is new, through the app window | Works, 6 of 6, 79 pictures. The new one was written for this stage: a duel on a frozen lake with blue flames, splinters of ice, a ribbon of light and lightning. Every picture was looked at, and corrected films were made again from the saved answers of the models |
| Whole films as a viewer sees them, measured without drawing (`tests/probe_film.py`) | Works for the six films, no problem in 79 pictures |
| The blind viewer | Events understood: football 71, robot 67, station 64, guitar 62, frozen lake 60, duel 50 %. Stage 4 had: guitar 69, duel 65, station 60, robot 60, football 43 %. In the first try of this stage football and station had 43 %. Three rules made the difference: whoever kneels at the start of a shot is first seen from head to foot, a cut waits until somebody has sunk down, and in a wide picture the camera shows the face of whoever does something. **In the duel nobody recognises the sweep of the legs.** The judge sees 9 to 12 stills of each action, so black-and-white frames and quick cuts count against a film |
| Tests | 471 without Blender and 41 with it, all passed |
| Old films | Three shots of the stage 2 films, 262 pictures, drawn again, are the same as with the code of `main`, pixel by pixel |
| Drawing time, nothing else running | 0.27 to 0.55 seconds for a picture. The frozen lake takes longest: two people, a forest, 620 flakes, flames and lightning. After stage 4 it was 0.24 to 0.45. The limit that the owners agreed on is 0.56, **so there is no room left for more in a full picture** |
| Cost | The words of a film, from the idea to script and voices, cost about 0.85 credits. This stage used 7.5 credits. 87.2 of the 100 credits for all stages are used |

**Found by looking at the films, and fixed:** Every lock of hair had a dotted bright edge, because this edge is thinner than a pixel. Now the bright line follows the whole head. Dust was first a heap of hard discs, then balls of cotton, and floated at the height of the hips of a girl who had landed. The old dust put grey boulders in front of her face. A model filmed the overhead kick of a film from the belly upwards, so nobody saw the ball. Mist on the ground turned a yellow coat brown. The focus went to the man whose eyes the camera had borrowed, and the whole picture was blurred. A blade that came at the audience was a blue spot. The arm of the guitar player went through his guitar. A silhouette "in front of the moon" stood in front of a mountain. Pale skin turned purple in the shade of a sunset, and brown at night. A model wrote "rain" once more as snow. A man who "lies there and breathes hard" got up first. Blue flames were green, burned only at the tip of the sword, and nobody saw them, because the picture showed the face. **Two crashes:** a room with windows down to the floor stopped the renderer, and so did every character of the character maker in the new code. The first came from stage 4. Both are fixed and tested.

**Still weak:** An axe that misses stops at the height of the hips, so the splinters of ice fly there and not from the ground. An effect belongs to one action: flames that run up a blade are gone in the next shot, unless the model lists them there again. It is told to now, but no film was made with that yet. Models like the new words: nearly every shot of a film gets some light of its own, although they are asked for two to five. Everything that flies is a flat form that faces the camera. Lamps light the actors without a shadow. Behind a close face there is mostly a soft wall of colour. White hair turns lilac in the shade of a sunset.

**Untested:** Windows. Films in Hindi and Marathi with the new light. Full quality for a whole film. No owner has seen these films yet.

## Film quality, stage 4: places and objects, Mac side, 27 December

Until now a place was made of 25 simple blocks, and most of what the user had described was missing: a classroom was two walls and a board, a station was a floor. Now a model describes the whole place in words: the kind of space, the light, the sky, the ground, its houses, plants and things, each with a colour, a number, a word for where it is, and the words of the scene that ask for it. **The model never writes a coordinate.** This computer finds a spot for everything, grows the plants, raises the houses, and clears the view for every shot.

| Item | Result |
|---|---|
| What can be described | 9 kinds of space from an open field to a cave, 9 times of day, 17 grounds. Plants grow from 12 forms, 9 leaves and 9 flowers in any colour, so a plant that does not exist is no problem. Houses are raised from 12 walls, 12 roofs, 12 kinds of windows and 18 extras. 148 things are ready by name, from a school desk to a rickshaw. Up to 4 things for which there is no word are built for the film from simple forms |
| What the app puts right by itself | Nothing modern in an old place, no pond on a roof, no throne without a king, no ladder that leans on a train. What the scene names and the model has forgotten is added, in the colour of the scene: the model had left out "a long dark blue train". Large surfaces get calmer colours than the actors. Light falls in where the windows are |
| Any answer of the model | 300 answers without any sense became places that pass the checks. In 120 more, nothing stands inside something else, outside of its room, or where an actor goes. Nine of them, one for each kind of space, were built in Blender, and from 7 random places nothing stood in front of the actors. All of this is in the tests |
| Stage hands | The place is the same in all shots, but for each shot everything goes away that stands between the camera and the actors, that somebody would walk into, or that would cut the picture in two. Behind a wall that goes away the room continues. A wide picture gets something low near the camera. Grass grows only where one looks, stays low where somebody goes and never covers a face |
| The **Place** panel on the **Idea** screen | Lists everything with the reason why it is there. A number can be changed and everything can be removed, and hardly anything else moves. What has found no room is named |
| "Change this place" with the real model | Works. "It is Diwali now: strings of lanterns over the ground and many oil lamps along the fence. No scooter and no water tanks." did exactly that and nothing else, in 8 seconds for 0.3 credits |
| Five complete scenes, the same as in stages 2 and 3, typed into the app window | Works, 5 of 5. Every picture was looked at. After the last corrections all five were made once more from the saved answers of the models |
| Whole films as a viewer sees them, measured without drawing (`tests/probe_film.py`) | Works for the five films, no problem in 61 pictures |
| The blind viewer | Events understood: guitar 69, duel 65, station 60, robot 60, football 43 %. Stage 3 had: guitar 56, duel 57 and 68, station 73, robot 68, football 68 %. **So for this judge the films are no easier to understand than before, and football is harder.** It is only asked what the bodies do, never how the place looks, and every film has a new script. In the football film the giant crosses his arms with his back to the camera, and nobody can see from a half picture that he is on his knees. It still helped: rain fell through the roof of the platform, the clock hung in the air, and a pale patch on the blackboard looked like a blade. All three are changed |
| Old films | Three shots of the stage 2 films, 262 pictures, drawn again, are the same as with the code of `main`, pixel by pixel |
| Drawing time, nothing else running | 0.24 to 0.45 seconds for a picture, a crowded roof takes longest. After stage 3 it was 0.31. The limit that the owners agreed on is 0.56. A place is built in under a second |
| Cost | A place costs 0.22 to 0.32 credits, a thing without a word 0.07. A whole film from the idea to the script and the voices costs about 0.8. This stage used 12.5 credits, most of it to try about 25 different places. 79.6 of the 100 credits for all stages are used |

**Found by looking at the films, and fixed:** everything was orange in a sunset, because the red tiles were lit by a red sun. "A soft light in the chest of the robot" put a chest of drawers into the snow. A ladder stood behind a head like antlers. The wall behind the camera had gone away, but the camera still believed in it and filmed a boy from the ceiling. "Dust in the light" became a cloud of dust at the feet of a boy who tiptoes. Now it floats in the sun. A man who was kicked off his feet fell, flew up and fell once more, because the model had written the fall twice. A hand with a sword hid the face behind it. A moon was built as an object and hung in the garden. A bare birch had leaves. White speed lines crossed the face of somebody who runs. A man who lies on his back and laughs was seen over the top of his head, so there was only hair.

**Still weak:** The actors are lit as by day, also at night beside a lamp, so they do not quite belong to the place. No snow, leaf or petal falls yet. Both belong to the next stage. Things with a name were made by hand: the same bench stands in every film, in other colours and with other wear. What has no name is built from simple forms and looks simple. The letters on the sign of the station are only blocks. Behind a very close face there is mostly a blurred wall. The model decides anew each time, so the same idea gives a different place in every run.

**Untested:** Windows. Films in Hindi and Marathi with the new places. Full quality for a whole film. No owner has seen these films yet.

## Film quality, stage 3: the camera, Mac side, 27 December

Until now a shot had one of 12 cameras, mostly level and from the side, every shot was one picture, and none could show a hand, a foot or only the eyes. Now the director describes every picture in words: what is seen, how large, from where, from which height, through which lens, how tilted, and how the camera moves. **The model never writes where a camera stands.** This computer tries up to 28 places that fit the words, or all sides if none of them is good, measures what can be seen from each, and takes the best. That costs no request.

| Item | Result |
|---|---|
| One action in several pictures | Works. A blow is shown by up to four pictures: the eyes before it, both fighters from head to foot, the blow itself from very near or through the eyes of the other one, and what it did. The film cuts shortly before a blow lands. A hand or a foot from very near shows the blow once more, after it was seen as a whole, and it is heard only once. Pictures without speech last 0.4 seconds or more |
| What the app puts right by itself | The first picture shows the place. A fight, fall, jump or run is seen from head to foot for nearly half of its time. No cut looks away before half of an action was seen. Until a blow lands both fighters are in the picture. Whoever speaks is seen. Two pictures in a row are never alike. Calm scenes keep at most two pictures, and a long picture from far away goes nearer when somebody begins something. Whoever is alone in a picture has room in front of the eyes |
| Any answer of the model | 600 random directions became 600 films that pass the checks. Before, 6 in 100 lost the whole direction, for example because one blow would have landed after the end of its shot. A smaller version is a test |
| The **Shots** screen | Shows the camera as a sentence and as eight fields. A new choice wins, and a word that contradicts it changes with it. Undo works. If no place fits, a simple camera is used and the screen says why, for example because a wall is in the way |
| "Ask Sarvam for a change" for an action with several pictures | Works, tried twice with the real model on the duel. "Film this picture from straight above" changed only that picture (0.13 credits). "She should block the sword instead of ducking, and then kick him away. Show it in three pictures" gave a new action with three pictures (0.29). The window lists only what is different |
| Another length, or deleting a picture, in the middle of an action | Works. Only the cut moves, and a deleted picture leaves its part to the next one. Before, a duck could have come too late for the sword |
| Five complete scenes, the same as in stage 2, typed into the app window | Works, 5 of 5. As long as before, but 69 pictures instead of 37, 2.3 seconds each instead of 4.2, the shortest 0.46, and 43 different cameras instead of 9. Every picture was looked at in eight steps. The last improvements of the cuts were applied to three of the films from the saved answers of the models, without new requests |
| Whole films as a viewer sees them, measured without drawing (`tests/probe_film.py`) | Works for the five films, no problem in 69 pictures: what the words name is in the picture and nothing stands in front of it, every blow is seen, whoever speaks is seen, the camera does not jump, is not in the ground, in a wall or in a body, and stays on its side of the stage. The check found all five kinds of cameras that were broken on purpose |
| The blind viewer | Events understood: station 73 %, robot 68 %, football 68 %, duel 57 and 68 % in two drawings, guitar 56 %. Stage 2 had 77, 62, 71, 68 and 72 %. **So for this judge the new camera makes the films no easier to understand, and rather a little harder.** It only sees still pictures, and with quick cuts it gets fewer of each movement. It still helped: a girl ran "towards nobody", because only she was in the picture, and nobody understood a sweep that was cut to a boot too early. Both are changed, and football went from 44 to 68 %. A part of that may be luck, because this judge is not steady |
| Cost | This stage used 14 credits, for 14 runs from an idea to a script, two rounds of plans before that, 8 visits of the blind viewer and two changes of a shot. The guitar film with its script, look, place and guitar cost 0.44. 67 of the 100 credits for all stages are used |
| Drawing time, nothing else running | 235 seconds for a duel of 747 frames, which is 0.31 seconds for a picture. Before stage 1 it was 0.28, after stage 2 0.33. The search for the camera is included |
| Imported characters and those of the character maker | Work, tried with one scene of ten pictures in Blender, not in a whole film. The camera never looks up at an imported character, because nobody knows whether they wear a skirt |
| Full quality | One shot of the duel drawn in 1920 x 1080. The whole films were only drawn as previews |

**Found by looking at the films, and fixed:** a fox was filmed from its side as if it wore a dress, because its design has a field for clothes that means nothing for a fox. The winner jumped up and cheered, and the film showed the loser meanwhile. Half of a fighter stood at the edge of the picture. A foot that kicks was filmed where the body stood, so the picture was empty. A hand was filmed from behind the fox that sniffed at it. A camera that rises jerked when somebody landed. An old man who lay on his back seemed to stand in front of a wall. Two pictures of somebody who lies there were nearly the same. "Goes nearer" went farther away from a face. Whoever stood up in a picture through the eyes of the other one lost the head, **and our own check had the same blind spot as the camera**, so it now also asks a simple question: is the head in the picture?

**Found in the script, not in the camera:** a model gave the words of the brother to the sister, and in the next try wrote "[growl]" instead of the words that the user had put in quotation marks. Words in quotation marks are now taken as they are, and "He says" decides who speaks if there is only one man. A guitar that lay on the ground first was built as a thing that stays there, and the boy played the air. What somebody does with an object now says how it is held.

**Old films:** three shots of the stage 2 films, 262 pictures, drawn again, are the same as with the code of `main`, pixel by pixel. They keep the 12 old cameras.

**Still weak:** the places. Behind a close face there is often only a plain wall or a hill, and the same scene once got a dark, empty football ground. A sword that is pointed at the audience cannot be seen, because it is only a dot. Whether the cuts are exciting depends on the answer of the model, which is different every time.

**Untested:** Windows. Films in Hindi and Marathi with the new camera. No owner has seen these films yet.

## Film quality, stage 2: bodies that act, objects, and a camera that shows it, Mac side, 27 December

**The first version of this stage was bad, and an owner rejected it.** On 26 December a language model wrote where hands and feet go at every moment of a film. It cannot see a body. Its numbers were valid and the movement made no sense: a man lay folded on his head, a goalkeeper squatted for no reason, a fox stood still for a whole film. **All tests passed, because they only measured geometry:** nobody in the ground, every blow touches, the sword stays in the hand. No test asked whether anybody understands the film, and only one picture in 18 had been looked at. That code is gone.

Now the model only directs with words. It gets the whole scene and picks from 112 actions, such as `duck`, `hug`, `help_up` or `cry`, with their order, manner and direction. The movement of every action was made by hand and checked picture by picture. The app works out the timing, the distances, who still lies on the ground in the next shot, and where the camera has to stand.

| Item | Result |
|---|---|
| Five complete scenes, written like a director with place, people and 7 or 8 shots, typed into the app window | Works, 5 of 5: sword duel, farewell at a station, football, robot and fox, guitar. 22 to 38 seconds each. Every shot was looked at in steps of 8 to 10 frames |
| **New: a blind viewer.** A model that has not read the scene says what it sees, and another one compares that with the scene (`python -m aniforge.lab.viewer PROJECT`) | Events understood, first version of this stage: duel 0 %, football 33 %, guitar 0 %, robot 17 %. Now: station 77 %, guitar 72 %, football 71 %, duel 68 %, robot 62 %. **The judge is strict and not steady:** two drawings of nearly the same duel got 66 % and 46 %, the station film got 91 % once, and it took a crying woman for one with a camera. It finds nonsense, but it does not replace an owner |
| Every action with five bodies, in the real Blender | Works, no problem in 15,667 frames each for a woman, a child, a robot and a figure from the character maker, and 2,726 for a fox. The test asks for meaning: who cries has the hands on the face, who is swept lies on the back, a kicked ball is gone, whoever leaps over somebody does not go through them. It also plays 30 random chains of actions with a sword, a suitcase, a guitar, bread, a cup or nothing in the hands, and no hand, elbow, foot or knee jumps from one frame to the next |
| Whole films as a viewer sees them, measured without drawing | Works for the five films: heads and the parts that matter are in the picture, no cut in the middle of a fall, no two people in each other, nobody filmed from the feet upwards, no hand or knee that jumps |
| Objects | Swords, a football, a suitcase that hangs from the hand, an electric guitar. An instrument that the model builds lying on its back is turned to the audience |
| Cost and time | About 0.8 to 1.4 credits for a film with its script, looks, place and objects, in 13 to 24 seconds. Watching a film with the blind viewer costs 0.2 to 0.7 |
| Drawing time, nothing else running | 240 seconds for a duel of 723 frames, which is 0.33 seconds for a picture. Before stage 1 it was 0.28. The films with a dark, soft look take longer, up to 11 minutes with a second film drawn at the same time |

**What was wrong on the way, and is fixed:** animals did not move at all when they sneaked, and their hind legs came out through the back when they lay down. A real fox was designed as a boy with fox ears. The camera looked down at the floor whenever a child crouched. Two people hugged a suitcase that was between them. A laughing old man was only hair and beard. Old films briefly got the new moves, which a test of the old films found.

**Found only after the first commit of this version:** hands that jumped up to 80 cm from one picture to the next, for example when a fighter raised the sword or two people took each other's hands. The test had only followed head, chest and hips. A child with a lively temperament threw the heels through the hips at every running step. Whoever got up from the back alone rose like a plank, because an edit had cut off that part of the code. The camera went up together with somebody who jumped, so nobody could see the jump. A goalkeeper stood in a cloud of dust before he dived, because the dust came at the start of a shot. The very first picture of a fresh Blender differed from the same picture drawn later in 3 pixels, by 4 of 255 steps of brightness, so it is now drawn twice. The tests follow the hands, elbows, feet and knees too, and all five films were drawn again with these repairs.

**Still weak:** the places. Walls are plain boxes, a paper lantern may hang where none belongs, and the end of the platform is empty. There is no plain shirt or jersey, so a football shirt becomes an open jacket. Long coats and robes cut through a knee when somebody kneels. Two swords can cross in front of two people who only stand there. These belong to the stages for places and for characters.

**Untested:** Windows. Hindi and Marathi films with the new directing. The Mac owner has seen the five films and approved them.

## Film quality, stage 1: smooth movement, Mac side, 26 December

The goal is the quality of four reference videos, not their looks. The stages after this one: own moves and held objects, camera, places and objects, light and effects, direction. Eight fixed test ideas were made into films through the app before anything was changed.

| Measured in every shot, with the same scripts. Before: seven films, because the robot film crashed. Now: all eight | Before | Now |
|---|---|---|
| Frames in which a body does not move at all, middle value | 51 %, never under 50 % | 4 %. Robots with the temperament "mechanical" still stop on purpose, up to 83 % |
| Feet dragging over the ground, in each second | 4.6 cm, at worst 43 cm | 0 cm, at worst 3.8 cm |
| Sudden change of speed of head, chest or hands, away from hits | 5.2 metres per second, at worst 24 | 1.6, at worst 20, in a heavy punch that misses |
| Blows, people | Largest gap 0.6 cm | 0.5 cm |
| Drawing time of the duel, 500 frames, nothing else running | 140 seconds | 138 seconds |

`tests/probe_motion.py` measures this for any finished job.

New: moves join without a jerk, bodies in the air fall as things fall, a dodged blow swings on, fighters step and feint between blows, breath and small weight shifts everywhere. A fight shot now ends soon after its last action, instead of two people waiting on guard. Two attacks at the same moment become an attack and a counter, because the bodies went through each other.

**Which model can write a new move?** Tested with 12 wishes such as a slide, a backflip, drawing a sword and an overhead kick, in a language of named places instead of joint numbers. GLM-5.3 Flash gave a readable movement for all 12. DeepSeek V4.1 Flash was as good in 7 and refused 5 because of too many requests at once. Sarvam 105B was clearly weaker. Judged from stick figures by the agent that wrote the test. Not yet part of the app.

**Problems found and fixed:** a robot with armour stopped the renderer. A fighter fell at the start of a kick instead of when it landed, if the director had planned the fall itself.

**Still weak, seen in the eight films:** a runner leaves the picture or runs through the camera. Swords, a guitar and a ball are missing. Lanterns stand in a flower field. The same guard stance fills most of a fight. These are the next stages.

**Untested:** Windows. The look was judged only by the agent that made it.

## Designed characters and new fight movement, Mac side, 26 December

| Item | Result |
|---|---|
| Characters from words: people, animals, dragons, robots, spirits | Works through the app window. A Sarvam model picks the design, our own code sculpts, paints and rigs it. No character is made by hand. Both owners agreed to the new source type `design` in `shared/` |
| Eight plain requests to the real model | Works, 8 of 8 gave a usable design in 1.5 to 3 seconds. **A baby triceratops became a small dinosaur with a sail:** there is no neck frill and no nose horn in the list. A sword is reported as not available |
| Idea to preview film with such characters | Works, 4 ideas: leopard against robot, girl and dragon twice, a fight with kicks. Script, designs and voices took about 25 seconds, the pictures 2 to 5 minutes. The first run stopped at the last step, see below |
| Kicks and punches | Rebuilt: weight shift, raised knee, snap, stop, recoil, turning hips and standing foot. Lengths and moments of contact are unchanged, so script and sound still fit |
| Every blow touches | Works for people, four legs, birds, a snake, a ghost and a robot, against nothing, a block and a dodge. People: largest gap 0.6 cm. Creatures: under 5 cm in depth and 30 cm in height, because a head or a paw is large |
| Temperament | Ten kinds. They change stance, walk and idle gestures |
| Change by hand | Works. Every choice is a field on the Characters screen, with undo |
| Older drafts | A preview drawn with the old moves is drawn again. A final film keeps its pictures |
| Windows | **Untested** |
| Look | Judged only by the agent that made it. Neither owner has approved it |

**The Last Gate is unchanged as a file.** Rendering it again would show the new movement.

**Problems found and fixed:** a voice up to one frame longer than its shot passed the check in the app, but stopped the film at the end. A red dragon vanished in front of a red valley, so the set now turns to ash where it has the colour of a creature. The camera filmed whoever stood still while the other one roared. In the style `vivid` skin became orange.

**Still weak at that time:** nothing could be held in a hand, see stage 2. City towers and power lines appear in places that should have none, because the model picks them for the set. Robots and spirits have simple hands. The free shapes of the workshop remain for things without a body plan.

## Windows character workshop

- Windows tests passed in groups with 208 non-renderer checks and 14 Blender checks, including the new workshop rig export. One Unix shell stand-in was skipped. The earlier 214-test run below predates the workshop.
- Tested GLM and DeepSeek with an original clockwork owl brief, then used its Blender render as the reference for a jade variant. The ledger estimated 2.12061 credits in total for these workshop runs. No speech requests were made.
- The first owl lacked a second eye. The builder now mirrors a lone eye when the design specifies a pair. Blender adds bridges at joint gaps. GLM flagged other differences, and revisions still missed some details. For the local Jade Clockwork example we manually removed a dark panel that covered the cream breast.
- Reopened the edited example in Blender 5.3.1 and verified 7 bones, 60 bound meshes and wing movement. The Windows app opened the saved project and offered playback of the 72-frame preview. The workshop exports a posed rig and uses rigid skinning. Accurate reconstruction from one image and general motion retargeting remain unverified.
- The optional `build` source requires the matching Windows branch renderer. Cross-platform review is pending.

## Windows director branch

- Windows regression run with Blender 5.3.1 passed 214 tests. One test using a Unix shell stand-in was skipped. Reopened both generated projects in the app and verified that each offers playback and an optional still review. A separate three-frame hold and custom profile rendered successfully.

- Token Factory is enabled by default on this branch. Two original silent prompts ran twice on Windows using Sarvam 105B, GLM-5.3 Flash and DeepSeek V4.1 Flash. The first renders exposed unwanted fiery auras, clenched waving hands, lost ice detail and missing harbour landmarks. The revised renderer adds articulated hands, separate trouser colours, profile meshes, faceted ice, sailboats and lighthouses.
- Blender 5.3.1 exported both revised scenes as 640×360 H.264 previews at 24 fps. The harbour comedy has 360 frames and the ice mystery has 357. Verified the frame counts, container durations, motion and absence of dialogue tracks in the render jobs. Both use a single actor and one location. These checks do not establish visual quality for arbitrary prompts.
- GLM reviewed one confirmed test still. DeepSeek proposed `drift_slight` to follow the wave. The test left the original shot intact. The local token ledger estimated 0.87385 credits for the new model tests, including the two design passes and the review and edit. No paid speech request was made in those tests.
- The new project fields and gestures require this branch's renderer. The shared format changes are local to this branch pending cross-platform review.

- Verified two original ideas with Sarvam 105B and rendered four Blender 5.3.1 stills on Windows. The two characters received the same name, but their dimensions, hair, wardrobe and environments differ. Revised the framing and removed unwanted rain, then rendered again. The two Flash lines passed the transcription check. Estimated total including retries was 0.6414 credits rounded up.
- A generated detail could collapse to a point. The director now omits invalid details and reports the omission. The maker still uses humanoid rigs, garment and hair foundations. It can miss visual details and produce intersecting accessories.
- Verified preview selection, account billing, tags, length bounds and price reconciliation offline. The preview speech model has not been tested live. Without a preview price, account-billed speech is tracked as characters outside the local credit total.
- Existing jobs without a setting use the courtyard. The new location and sculpt fields need matching app and renderer copies. Cross-platform comparison of these new designs is untested.

## G0 Checks, Mac side

| Check | Result |
|---|---|
| API key | Works, with Saaras v4, Sarvam 105B and Bulbul v4 Flash |
| 16 pilot clips | Works, made with public Flash. Not made with the preview model: its ID and tags are not on this Mac yet |
| Words in the pilot clips | Saaras heard the right words in 16 of 16 |
| Cost of a voice line | 0.03 credits for a 16-character line, by the price list. Not yet compared with the dashboard |
| Blender 5.3.1 from Python, hidden, with EEVEE | Works on the Mac |

**Problem found: Flash does not whisper.** Its "whisper" is quiet normal speech: 9 dB softer than neutral, but the voice still sounds in it as strongly as in neutral (periodicity 0.84 to 0.89 against 0.86 to 0.87). Nobody has listened to the clips yet.

## G1 Agreement

| Item | Result |
|---|---|
| Project format, shot plan format, checks | Works. The Windows side reviewed the contract and kept all IDs, see [its report](aniforge/blender/STATUS.md) |
| Sample job, with a test tone instead of a voice | Works on both. See G2 for the comparison |
| Catalogue | 20 moves and 12 cameras named. Clip, length, contact and reach are still empty. The renderer's README proposes lengths and contacts, and both sides must agree before they go in |

## GL One spoken line, Mac side

| Item | Result |
|---|---|
| Shouted Hindi line with mouth shapes, made from the app window | Works. 1.9 seconds, Saaras heard every word |
| All 8 film lines with Flash, as a job folder | Works. Every word check passed and every line fits its shot. The folder is `local/first_cut/last-gate/render`, which Git ignores, so copy it to the Windows laptop by hand. It is set to the final 1080p render and holds the captions. The preview is in `out/preview/film.mp4` |
| Mouth shapes on a face | Works. In the film file all 8 voices start exactly where their mouth movement starts. Nobody has judged how well lips and voice fit |

These are first takes with the default voices. Nobody has listened to them, and no Hindi or Marathi speaker has checked the lines.

## G2 Joining

| Item | Result |
|---|---|
| The app starts Blender, shows progress, reports the reason of a failure, stops it | Works on the Mac |
| First renderer, `aniforge/blender/` | Works on the Mac. On Windows it made the sample job, the same scene with two real characters, and The Last Gate. **G2 is done: the same job gives the same film on both computers** |
| The Last Gate on Windows 11, compared with the Mac | Works. 1080 pictures in 252 seconds, same film length and size, sound 0.9999 alike. 61 of 67 compared pictures have no visible difference, and the three worst differ in 1 pixel of 230,400. This is the 640×360 preview. The result is on the branch `windows-test-package` |
| Sample job, Windows film against Mac film | Same length, size and sound. In 51 compared pictures, one of every four, at most 0.19% of the pixels look different, half of the pictures stay under 0.02%. Pictures four frames apart differ by 5% or more. Measured on the compressed films, and the Mac used the caption pictures from Windows |
| Windows changes of 25 December, checked on the Mac | All 147 tests and the 3 checks in `aniforge/blender/probe_windows.py` pass. The 8 voices of the first cut pass the new check that a line fits its shot |
| Package for Windows, `local/AniForge_Windows.zip` | Works on the Mac from a freshly unpacked folder: 1080 pictures, 67 of 67 compared without a visible difference, 175 seconds. It notices missing shadows and a pose that is two frames late. It ran on the Windows laptop on 25 December. It is on the branch `windows-test-package` |
| The Last Gate as a preview, started by the app's own code | Works. 15 shots, 45 seconds, 640×360, H.264 and AAC, captions in Hindi and Marathi. 3 minutes 20 seconds on the M4. After a change to one shot of 3 seconds: 23 seconds |
| Every blow touches | Works. 126 fights: 7 attacks, both sides, 3 pairs of sizes, against nothing, a block and a dodge. The largest gap is 0.5 cm. The same with the pixiv characters: 84 fights, against each other and against one of ours, largest gap 0.2 cm |
| Every move, direction, camera and effect | Works. The camera stays in the courtyard and never jumps |
| Only changed shots are made again | Works. A stopped render goes on where it was, and gives the same files again |
| Final 1080p | Rendered on Windows, see G5 |

**The characters are stand-ins**, built from simple shapes by our own code. Two complete CC0 characters from pixiv are in `aniforge/assets/pixiv/`, added by the Windows side, and can be imported. The pictures were judged only by the agent that made them.

**Problems found and fixed**

- Blender tears Hindi and Marathi letters apart. The app draws the captions now, and the renderer lays them over the film.
- Small fighters missed the head of tall ones by up to 24 cm. They leap now.
- Blender hides the date and render time in every picture. This is switched off, also in the film.

**Not done:** swinging hair on imported characters. The hands of the maker's characters are always fists.

## G3 Characters, G4 Story and retake

| Item | Result |
|---|---|
| Window with Idea, Characters, Shots, Export and Settings | Works on the Mac. Tested without a screen, and opened once as a real window. The Mac side's owner used it by hand on 25 December, see the next row |
| First use by hand | **Got stuck.** An English character had no voice: the app offered 11 languages, but had voices for Hindi and Marathi only. Fixed: English, Bengali, Gujarati, Kannada, Punjabi, Tamil and Telugu have voices now. Each of the 22 new voices made a real clip, and Saaras heard the right words in all 21 that it checked. Malayalam and Odia are not offered, because Sarvam names no Flash voice for them. Punjabi and Tamil have men's voices only. The note about missing parts looked like an error and now says that you can go on. A copy of the owner's own story then became a preview film in 105 seconds |
| Spoken idea to finished preview video | Works, 3 of 3 times, in 104 to 115 seconds and for about 0.5 credits: 9 shots, 24 to 25 seconds, with voices, captions, rain and fights. A script pressed the app's own buttons, from "Record" to "Render a fast preview", and no code or file was edited. **The recording was a machine voice** given to the app in place of the microphone. Saaras heard the right words in all 15 lines. Nobody has judged the stories or listened to the voices |
| Anime style from the description | Works on the Mac. Six styles: cel-shaded, soft pastel, dark 90s, black-and-white manga, bold and vivid, neon night. Sarvam 105B picks the closest one from the idea: right for 8 of 8 ideas in English, Hindi and Marathi, two of them without any wish for a style. The user can change it on the Idea screen. **Only these six:** any other wish becomes the closest of them, and the app says which. Cel-shaded is the look of the approved film: all 15 stills of The Last Gate are the same files as before. Nobody has judged the five new looks yet, and they were not drawn on Windows |
| One wrong move corrected by hand | Works. The move was given to the other character on the Shots screen, and the new preview took 19 seconds instead of 98, because only that shot was rendered |
| Sarvam 105B writes a valid script | 10 of 10 ideas, 2.6 to 5.1 seconds each. Nobody has judged the stories |
| "Make this shot angrier" | Works. The line becomes angry, but the camera and strength stayed the same |
| Undo, versions of a line, a longer shot for longer speech | Works |
| Character parts from a description | Works. Wishes that are not in the list, such as a spear, are reported |
| Import of `.vrm`, versions 0 and 1 | Works, also with real characters from outside. Both pixiv characters were imported in the app window with its own buttons and licence question, drawn, and rendered as a preview of the sample: once both, once one of them with one of ours. They move, speak and fight. A script pressed the buttons and gave the file path, so the Mac's file dialog itself was not used |
| Look of Tara, Rudra, the first shot and the film's style | Approved on 25 December by the Mac side's owner, who reports that the Windows side approved too. Rudra has grey hair now, because he is the older teacher. His face still looks young. The sample scene keeps his dark hair |
| Tara and Rudra made in the app | Works, so G3 is done. A script typed both descriptions on the Characters screen. Sarvam 105B chose body, hair, extra pieces and Tara's sizes and outfit as approved. The rest was set with the app's own menu, sliders and colour dialog: 5 changes for Tara, 10 for Rudra. The parts, the pictures and all 15 shots are exactly the approved ones |
| 105B and the outfits | **Weak:** the list calls them only "Outfit 1" to "Outfit 4", so 105B gave Rudra the short coat instead of the long one, 3 of 3 times. With plain names it was right 2 of 2 times. See the proposal in `aniforge/blender/README.md` |
| Look of an imported face | **Not good yet:** in close-ups the shadow on the face has ragged edges around nose and mouth |
| Recording with the microphone | Untested |
| Character pictures, stills, preview | Work from the app window. Final video: see G2 |
| Install from the README | Works on this Mac in a fresh copy, all tests passed. Untested on another Mac |
| The app on Windows | Untested |

**Problem found and fixed: an imported character next to one of ours stopped the renderer.** Blender remade the bones of the imported one while ours was built. The fight test covers this pair now, and fails without the fix.

**Problems found in the first spoken film, and fixed.** The film was complete without an error, but these things in it were wrong:
- One of the three fights had a camera so close that the kick was not in the picture. The app now uses only cameras that show both fighters, and changes the camera between two fights.
- The script spoke of swords and a halberd, which the film cannot show. 105B is now told that they fight with bare hands: no weapon in 11 of 11 later scripts.
- 105B gave a character nearly white skin that nobody asked for. Without a wish, the skin keeps the normal colour now.
- While this was being fixed, one description no longer said man or woman, and a brother became a woman. Every description starts with that now: right for 14 of 14 characters since then.
- The first voice was chosen by language only, so a woman who speaks Marathi got a man's voice. It fits the body now. Measured pitch: 186 to 320 Hz for the women's voices, 100 to 152 Hz for the men's. One voice with a man's name, `advait_hi_character`, sounds high (241 Hz), but it is never the first choice.
- Once, one character attacked and blocked at the same time, and once two characters had the same name. The app now prevents both.
- Small ones: the project folder stayed "untitled", and "Rendering shot 9 of 9" stayed on the screen after the end. A story that failed its check twice would have shown a raw program error.

**Still weak:** the ending does not always follow the idea. In the last film the brother remembers, but nobody sees him give up. A second try or the Shots screen helps. Very dark eyes are drawn grey.

**Problem found and mostly fixed: 105B answers were cut off.** The JSON schema only limited what it could write, and the model was never shown it. With the schema in the text, 84 of 85 answers were complete. The app asks again when one is cut off, and that worked for the other one.

## G6 Voice test

| Item | Result |
|---|---|
| 64 clips with public Flash | Works. All 64 are different. Checked again on 25 December with the stricter word check: Saaras heard the right words in 64 of 64, and what it heard is now stored with the clips. 0.033 credits each |
| Listening pages, Hindi and Marathi, 32 clips each | Work in the built-in browser. All 32 Hindi clips were played (muted) and answered, the Marathi page was stopped early after 3. Both answer files were counted correctly, then thrown away |
| Report | **Not finished.** No listener has answered yet: 0 listeners, 0 answers, so there is no score. `local/voice_test/flash/report.md` holds the word check and waits for the answer files |
| 64 clips with Sarvam's latest TTS model | Works, made on 26 December with one woman and one man per language. Saaras heard the right words in 64 of 64. The listening pages are in `local/voice_test/preview/`. Nobody has listened yet, so there is no score. Its price is not published, so the app counts characters: 1,683 so far |
| The app with Sarvam's latest TTS model | Works. One film got new voices through the app: a sample for each character is approved first, then each line is made again. The words were right in 4 of 4 lines, and one shot was lengthened for a slower line |
| Loudness with that model | The tags alone left a whisper only 2.4 dB below the loudest direction. The app now sets a loudness for each direction. Measured in 8 new clips: whisper -21 dB, normal speech -12 dB, shout -8 dB, no distortion, all words right. The 64 test clips were made before this change |

Average loudness of the 8 clips of each direction: whisper -22.0 dB, sad -15.9, fear -15.6, neutral -13.9, confused -13.7, happy -12.8, angry -10.3, shout -8.4.

The pages are `local/voice_test/flash/listen_hi-IN.html` and `listen_mr-IN.html`, about 5 MB each. A fluent speaker must approve the two test sentences before listeners hear them.

## G5 Film, prepared on the Mac side

| Item | Result |
|---|---|
| Voice auditions with Flash: 3 voices each for Tara and Rudra, one loud and one quiet line | Works, 12 of 12 had the right words. The Mac side's owner chose `ishita_hi_social` for Tara and `mukul_mr_stories` for Rudra on 25 December |
| Words of the 8 film lines | Approved by a fluent Hindi and a fluent Marathi speaker, as the Mac side's owner reports |
| Film voices with Flash | Works. Both voices were set on the Characters screen and the versions made on the Shots screen by a script that pressed the buttons. Three versions of each line, and Saaras heard the right words in all 24. The versions in use were chosen by measured loudness, pitch and length. The approved film holds one version of each line. `local/film_voices/listen.html` has all 24 |
| Preview of the film with these voices | Works. All 8 lines start within a millisecond of their place, none is cut off, and the lips follow the voice |
| Laugh in line 5, cough in line 6, whisper in line 2 | **Not in the voices.** Flash has no documented way to ask for a laugh or a cough, and its whisper is quiet normal speech |
| Captions in the first cut | The same words as the lines, 8 of 8 |
| Speech in the first cut | Ends inside its shot, 8 of 8 |
| Loudness of the whisper in the first cut | -16.9 dB, about as loud as the sad line (-15.7). At full strength the test clips are near -22 dB, so raise the strength of shot 3 and listen |
| Rain, hits and the sound mix | Works on the Mac, in every film the app makes. The plan gives sound to the Mac side, so nothing was left to agree. The sounds are calculated by our own code: no sound file, no download, no licence. In the 45-second film each of the 5 hits sounds on its own frame, and a harder blow is louder. The rain is 18 to 28 dB softer than each spoken line, and Saaras still heard the right words in 8 of 8 lines of the finished film. Nothing clips. The approved film holds this mix |
| Pictures after the change | The timing of hits moved into one rule for picture and sound. All 288 pictures of the 5 fight shots stayed exactly the same |
| Package for the final 1080p film, `AniForge_Final.zip` | Ready, on the branch `windows-test-package`. It holds the same job as the app's button "Save the job folder". Tested on the Mac from a freshly unpacked folder with 2 of the 15 shots: right size, sound and look. Two pictures of every shot were drawn in 1080p and looked at. On the Mac a picture takes about 1 second and 1.8 MB, so the film needs about 2 GB while it is made |
| The final 1080p film from Windows | Technically right. Windows made 1080 pictures in 604 seconds, and its own four checks passed. Checked again on the Mac: 1080 frames, 1920×1080, 24 per second, 45 seconds. Every frame, made as small as the preview, matches the Mac's preview: 1.6 % of a typical frame differs, 4.4 % at worst. No frame is missing, late or black. The sound has no shift and no clipping, and no line is cut off by the next shot. The film is `local/final_result/result/film.mp4` and is not in Git |
| Look of the final film | **Approved by both owners on 25 December**, as the Mac side's owner reports. The film stays as it is, with three weak spots that were shown before the approval: the title covers Rudra's mouth in shot 15, Rudra's own arm hides the punch in shot 7, and in shot 6 his guard hand goes into Tara's neck and later comes up to her mouth |
| Sounds that are not there | Steps, clothes, the glow of Tara's power, music. Nobody asked for them yet |

**Problem found and fixed: the word check missed a wrong word.** It only counted how many letters differ. So "ये आख़िरी बार है" (this is the last time) passed for "ये आख़िरी वार है" (this is the final blow), and करू passed for गुरू. Another consonant now counts as another word, while spellings such as गयी and गई still match. Of all 30 film clips made so far, 6 had a wrong word and were replaced, 5 of them in line 7. That may be the voice, or Saaras may write the more common phrase, so a person should listen to line 7 first. The 12 auditions pass the new check too. What Saaras heard in the 64 clips of the voice test was not kept, so those must be checked again before the report.

## Screens of the app

Walked through as a new user on 25 December, with pictures of every screen. No screen said what to do next, and several blocked the user without a reason.

| Part | Result |
|---|---|
| One next step | A bar at the bottom of every screen names the next step, and its button does it. Tested by pressing only this button: with the real Sarvam from a new idea to all 5 voices (16 seconds of waiting), and with the real Blender from a copy of a real project to a finished 23-second preview (95 seconds) |
| Reasons | A blocked video names every reason in words: "Shot 4 is too short for the line of Aarav", not `shot_04`. The button makes the shot longer |
| Characters | One button makes all characters and draws them. Voices have readable names and can be heard before they are used |
| Finished film | Still there after a restart. It can be moved through, saved elsewhere, and says when it is older than the last change |
| Smallest window, 1090 × 640 | Nothing is cut off at the side. A test measures every screen and every shot |
| **Fixed: the idea of one film replaced the idea of another** | Open film A, look at the Idea screen, go to another screen, open film B, close the app: film B then had the idea text of film A. Only this text was affected, not the script. The bug was in the pushed version before this one |
| **Fixed: two people in one description** | In that run 105B wrote the second man into the description of the first, and the note about missing parts then listed things that were there. Only the first person is kept now. Four of four answers after that named just the age as missing, which is right |
| **Fixed: tests saved into the user's film folder** | "New project" always used `~/AniForge`, also when the app was started with another folder. So test runs on this Mac left 7 films there. They were moved out, and a test now fails if it saves there |
| New look, 25 December | Dark, in the colours of our film. Our own film runs on the first screen, looks are chosen by picture, characters are shown as posters, and Shots and Export share a film strip. The design rules come from the skill `ui-ux-pro-max`, which is not part of this repository. No fonts or pictures from others were added: the trailer and pictures in `aniforge/app/art/` (3.6 MB) are our own renders of The Last Gate |
| Live pictures while Blender draws | Works with the real Blender: a 23-second preview in 95 seconds, and 29 seconds after one shot was made longer on the strip. The finished film then starts by itself |
| Speed | The window opens in 0.5 seconds. A redraw of a whole screen takes under 11 ms, a frame 3 ms. The trailer uses about a quarter of one processor core and stops when another screen or app is in front. Measured without a screen on the Mac |
| Less motion | The system setting is respected on the Mac and on Windows. The Mac part was tried with a test, not by changing the setting |
| Not tested | On Windows, and by a person who has not seen the app |

## Trying to break the app

| Try | Result |
|---|---|
| 4,750 random clicks and edits in 4 runs | No error. Saved file and window always agreed |
| Damaged project files | **Failed at first**: screens stopped working, and an ID such as `../x` was accepted, which could write outside the project folder. Fixed: a damaged project is refused and the damaged place is named. 6,095 damaged files after the fix, no error |
| 251,129 damaged `.vrm` files | Each was read or refused with a reason, no error |
| No internet, wrong API key | One clear sentence, nothing lost |
| Project folder deleted while open | The next change saves the project again. The voice files in it are gone |
| Unexpected error inside the app | Shows a message now. Before, a click seemed to do nothing |

This was done by the same agent that wrote the app. G7 still needs a fresh reviewer.

## Credits

23.7 of 700 used, counted by the app from the price list. Not yet compared with the Sarvam dashboard.

## Waiting for people

- Both sides: agree to the new proposal for outfit names in `aniforge/blender/README.md`.
- Both sides: write the first two proposals of `aniforge/blender/README.md` into `aniforge/shared/`. The Windows review supports both (caption pictures, lengths of the moves).
- Owner: preview model ID, tags, voices and price in `preview.local.json`, and approval of further downloads (VRM add-on, moves).
- Fluent speakers: approve the two test sentences of the voice test.
- Listeners: three per language for the voice test.
- Owner: a licence for this code, and approval before the repository becomes public. Blender's makers ask that published scripts which use its Python functions have a GPL-compatible licence, and `aniforge/blender/` does.

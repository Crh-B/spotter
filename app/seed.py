import os
from .db import q, x, one

# slug, name, grp, muscles, load, needs, lo, hi, spine, solo, start_m, start_f, per_side, cues, harder
# load: barbell | ez | db2 (pair of dumbbells) | db1 (one dumbbell) | body | time
E = [
 ("back_squat","Back squat","squat","Quads, glutes","barbell","rack",6,10,1,1,30,15,0,
  "Bar across the upper back, feet shoulder width. Sit down between your hips, knees tracking over toes, chest up. Go as deep as you can keep your heels down and back flat, then drive up.",""),
 ("goblet_squat","Goblet squat","squat","Quads, glutes, core","db1","",8,12,0,0,12,7,0,
  "Hold one dumbbell upright against your chest. Squat down between your knees keeping the chest tall, then stand.",""),
 ("bw_squat","Bodyweight squat","squat","Quads, glutes","body","",10,20,0,0,0,0,0,
  "Arms out front for balance. Sit back and down, heels on the floor, then stand tall.","Slow the lowering to 3 seconds or pause at the bottom"),
 ("split_squat","Split squat","legs","Quads, glutes","db2","",8,12,0,0,4.5,2,1,
  "Long stance, one foot forward. Drop the back knee straight down towards the floor, then push up through the front foot. Do all reps, then switch legs.",""),
 ("rdl","Romanian deadlift","hinge","Hamstrings, glutes, lower back","barbell","",8,12,1,0,30,15,0,
  "Stand holding the bar at your thighs. Push your hips back with a slight knee bend and slide the bar down your legs, back flat. Stop at mid-shin or when your hamstrings are tight, then squeeze glutes to stand.",""),
 ("db_rdl","Dumbbell Romanian deadlift","hinge","Hamstrings, glutes","db2","",8,12,0,0,9.5,4.5,0,
  "Dumbbells in front of thighs. Hips back, flat back, lower the weights along your legs until the hamstrings are tight, then stand.",""),
 ("glute_bridge","Glute bridge","hinge","Glutes, hamstrings","body","",10,20,0,0,0,0,0,
  "On your back, knees bent, feet flat. Drive through the heels to lift the hips until knees, hips and shoulders line up. Squeeze for a second at the top.","Do it one leg at a time"),
 ("bench_press","Bench press","push","Chest, triceps, front shoulders","barbell","rack,bench",6,10,0,1,30,15,0,
  "Eyes under the bar, shoulder blades pinched back and down, feet planted. Lower the bar to the lower chest with elbows about 45 degrees from your body, then press up and slightly back.",""),
 ("db_bench","Dumbbell bench press","push","Chest, triceps","db2","bench",8,12,0,0,9.5,4.5,0,
  "Flat bench, dumbbells over the chest. Lower until your upper arms are just below the bench line, then press up. If a rep fails, drop the dumbbells to the sides.",""),
 ("incline_db_press","Incline dumbbell press","chest","Upper chest, front shoulders","db2","bench",8,12,0,0,9.5,4.5,0,
  "Bench at about 30 degrees. Lower the dumbbells to the outside of your upper chest, then press up.",""),
 ("pushup","Push-up","push","Chest, triceps, core","body","",6,15,0,0,0,0,0,
  "Hands just wider than shoulders, body in one straight line. Lower the chest to the floor and press up. Too hard: put your hands on the bench.","Raise your feet on the bench, or lower for 3 seconds"),
 ("incline_db_fly","Incline dumbbell fly","chest","Upper chest","db2","bench",10,15,0,0,4.5,2,0,
  "Bench at a low incline, slight bend in the elbows. Open your arms wide until you feel a stretch across the upper chest, then bring the dumbbells back together above your collarbone. Keep this one light.",""),
 ("incline_db_curl","Incline dumbbell curl","arms","Biceps","db2","bench",10,15,0,0,4.5,2,0,
  "Bench halfway up. Lie back and let your arms hang straight down behind your body, palms forward. Curl up without letting the elbows drift forward, lower slowly to a full stretch. Use less weight than a standing curl.",""),
 ("seated_db_curl","Seated dumbbell curl","arms","Biceps","db2","bench",10,15,0,0,7,4.5,0,
  "Bench upright, back against the pad. Arms hanging by your sides, palms forward. Curl both up, squeeze, lower slowly. Sitting stops you swinging the weight up.",""),
 ("seated_oh_tri_ext","Seated overhead triceps extension","arms","Triceps","db1","bench",10,15,0,0,7,4.5,0,
  "Bench upright, back against the pad. Hold one dumbbell overhead in both hands, lower it behind your head by bending the elbows, keep them pointing forward, then straighten.",""),
 ("chest_row","Chest-supported dumbbell row","pull","Upper back, lats, biceps","db2","bench",8,12,0,0,9.5,4.5,0,
  "Bench halfway up. Lie chest-down on it with your feet on the floor and the dumbbells hanging straight down. Pull your elbows up and back, squeeze the shoulder blades, lower fully. The bench carries your body, so the lower back gets a rest.",""),
 ("incline_y_raise","Incline Y-raise","shoulders","Rear shoulders, upper back","db2","bench",10,15,0,0,2,2,0,
  "Bench halfway up. Lie chest-down with your arms hanging. Raise them forward and out into a Y in line with your body, thumbs up, pause, lower slowly. Very light: the bare dumbbell bars are enough to start.",""),
 ("db_fly","Dumbbell fly","chest","Chest","db2","bench",10,15,0,0,4.5,2,0,
  "Flat bench, slight bend in the elbows. Open your arms wide until you feel a chest stretch, then bring the dumbbells back together as if hugging a tree. Keep this one light.",""),
 ("ohp","Overhead press","vpush","Shoulders, triceps","barbell","",6,10,1,0,20,10,0,
  "Standing, bar at the collarbone, glutes and abs tight. Press straight up, moving your head through once the bar passes, and finish with the bar over mid-foot.",""),
 ("db_shoulder_press","Seated dumbbell shoulder press","vpush","Shoulders, triceps","db2","bench",8,12,0,0,7,4.5,0,
  "Bench upright, dumbbells at ear height with elbows slightly forward. Press overhead without arching the lower back.",""),
 ("pike_pushup","Pike push-up","vpush","Shoulders, triceps","body","",5,12,0,0,0,0,0,
  "Hips high in an upside-down V. Bend the elbows to lower the top of your head towards the floor, then press back up.","Raise your feet on the bench"),
 ("bb_row","Barbell bent-over row","pull","Upper back, lats, biceps","barbell","",8,12,1,0,25,12,0,
  "Hinge forward to about 45 degrees with a flat back. Pull the bar to your lower ribs, pause, lower under control. No jerking from the hips.",""),
 ("db_row","One-arm dumbbell row","pull","Lats, upper back, biceps","db1","bench",8,12,0,0,12,7,1,
  "One hand on the bench, feet on the floor, back flat. Pull the dumbbell to your hip, elbow close to the body, lower fully. All reps one side, then switch.",""),
 ("db_pullover","Dumbbell pullover","pull","Lats, chest","db1","bench",10,15,0,0,9.5,4.5,0,
  "Lying on the bench, hold one dumbbell over your chest with both hands. Lower it in an arc behind your head with a slight elbow bend, then pull it back over the chest.",""),
 ("pullup","Pull-up","pull","Lats, biceps","body","pullup_bar",3,10,0,0,0,0,0,
  "Hang with hands just wider than shoulders. Pull your chest to the bar, lower all the way. Can't do one yet: jump to the top and lower as slowly as you can (count those as reps).","Add a pause at the top"),
 ("dips","Dips","arms","Chest, triceps","body","dip_bars",4,12,0,0,0,0,0,
  "Support yourself on straight arms. Lean slightly forward, lower until your upper arms are parallel to the floor, press up. Too hard: jump up and lower slowly.","Slow the lowering to 3 seconds"),
 ("ez_curl","EZ bar curl","arms","Biceps","ez","",8,12,0,0,15,7.5,0,
  "Elbows pinned to your sides. Curl the bar up without swinging, lower slowly for 2 to 3 seconds.",""),
 ("db_curl","Dumbbell curl","arms","Biceps","db2","",10,15,0,0,7,4.5,0,
  "Palms forward, elbows at your sides. Curl both up, squeeze, lower slowly.",""),
 ("hammer_curl","Hammer curl","arms","Biceps, forearms","db2","",10,15,0,0,7,4.5,0,
  "Palms facing each other. Curl up keeping the elbows still, lower slowly.",""),
 ("skullcrusher","EZ bar skullcrusher","arms","Triceps","ez","bench",8,12,0,0,12.5,7.5,0,
  "Lying on the bench, bar over your forehead with arms straight. Bend only at the elbows to lower the bar just behind your head, then straighten.",""),
 ("oh_tri_ext","Overhead triceps extension","arms","Triceps","db1","",10,15,0,0,7,4.5,0,
  "Hold one dumbbell overhead in both hands. Lower it behind your head by bending the elbows, keep them pointing forward, then straighten.",""),
 ("lateral_raise","Lateral raise","shoulders","Side shoulders","db2","",12,20,0,0,2,2,0,
  "Slight lean forward, soft elbows. Raise the dumbbells out to the sides to shoulder height, lower slowly. Light weight, no swinging.",""),
 ("rear_delt_raise","Rear delt raise","shoulders","Rear shoulders, upper back","db2","",12,20,0,0,2,2,0,
  "Hinge forward with a flat back (or lie chest-down on the incline bench). Raise the dumbbells out to the sides, squeezing the shoulder blades.",""),
 ("plank","Plank","core","Abs, core","time","",20,60,0,0,0,0,0,
  "Elbows under shoulders, body in one straight line, glutes and abs tight. Stop when your hips sag. Log seconds held.","Lift one foot, or move to a long-lever plank"),
 ("side_plank","Side plank","core","Obliques","time","",15,45,0,0,0,0,1,
  "On one elbow, body straight, hips high. Hold one side, then the other: each side has its own row for the seconds held.","Raise the top leg"),
 ("dead_bug","Dead bug","core","Deep abs","body","",8,15,0,0,0,0,1,
  "On your back, arms up, knees over hips. Press the lower back into the floor, then slowly lower the opposite arm and leg. Alternate. Count reps per side.","Hold a light plate in your hands"),
 ("leg_raise","Lying leg raise","core","Lower abs","body","",8,15,0,0,0,0,0,
  "On your back, hands under your hips. Raise straight legs to vertical, lower slowly without letting the lower back arch.","Do them hanging from a bar"),
 ("hang_knee_raise","Hanging knee raise","core","Abs, grip","body","pullup_bar",6,15,0,0,0,0,0,
  "Hang from the bar. Pull your knees to your chest without swinging, lower slowly.","Straighten the legs"),
 ("bird_dog","Bird dog","core","Core, lower back","body","",8,12,0,0,0,0,1,
  "On hands and knees. Reach the opposite arm and leg out long, pause for 2 seconds, return. Keep hips level. Count reps per side.","Pause for 5 seconds"),
 ("calf_raise","Calf raise","legs","Calves","body","",12,25,0,0,0,0,0,
  "Rise onto your toes as high as you can, pause, lower slowly. Use a step for more range.","One leg at a time"),
 # ---- more variety with the same kit ----
 ("close_grip_bench","Close-grip bench press","arms","Triceps, chest","barbell","rack,bench",6,10,0,1,25,12.5,0,
  "Bench press with hands shoulder-width apart and elbows tucked close to your ribs. Lower to the lower chest, press up.",""),
 ("floor_press","Dumbbell floor press","push","Chest, triceps","db2","",8,12,0,0,9.5,4.5,0,
  "Lie on the mat with knees bent. Press the dumbbells up, then lower until your upper arms rest on the floor. Pause, press again. Safe to push hard: the floor stops the weight.",""),
 ("front_raise","Front raise","shoulders","Front shoulders","db2","",10,15,0,0,2,2,0,
  "Stand tall. Raise both dumbbells straight out in front to shoulder height with soft elbows, lower slowly. No leaning back.",""),
 ("reverse_lunge","Reverse lunge","legs","Quads, glutes","db2","",8,12,0,0,4.5,2,1,
  "Stand holding the dumbbells. Step one foot back and lower the back knee towards the floor, then push through the front foot to stand. All reps one leg, then switch.",""),
 ("bb_glute_bridge","Barbell glute bridge","hinge","Glutes, hamstrings","barbell","",8,12,0,0,30,20,0,
  "Sit on the mat and roll the bar over your hips (fold the mat or a towel under the bar). Lie back, knees bent, and drive through your heels to lift the hips. Squeeze at the top, lower under control.",""),
 ("ez_reverse_curl","EZ bar reverse curl","arms","Forearms, biceps","ez","",10,15,0,0,10,5,0,
  "Hold the bar with palms facing down. Curl it up keeping the elbows pinned, lower slowly. Use less weight than a normal curl.",""),
 ("db_kickback","Triceps kickback","arms","Triceps","db2","",10,15,0,0,2,2,0,
  "Hinge forward with a flat back, upper arms pinned along your sides. Straighten the elbows to send the dumbbells back, squeeze, return.",""),
 ("diamond_pushup","Close-hand push-up","arms","Triceps, chest","body","",5,12,0,0,0,0,0,
  "Push-up with hands close together under your chest and elbows brushing your ribs. Too hard: hands on the bench.","Raise your feet on the bench"),
 ("mountain_climber","Mountain climbers","core","Abs, hip flexors","body","",10,20,0,0,0,0,1,
  "Start at the top of a push-up. Drive one knee towards your chest, then switch legs, keeping hips low. Count reps per side.","Go faster, or pause each knee for a second"),
 ("hollow_hold","Hollow hold","core","Abs","time","",15,45,0,0,0,0,0,
  "On your back, press the lower back into the mat. Lift shoulders and legs a few inches and reach your arms overhead. Hold. Too hard: bend the knees. Log seconds held.","Rock gently while keeping the shape"),
 ("reverse_crunch","Reverse crunch","core","Lower abs","body","",8,15,0,0,0,0,0,
  "On your back, knees bent over hips. Curl your knees towards your chest so the hips lift off the mat, lower slowly.","Straighten the legs"),
 ("superman","Superman","core","Lower back, glutes","body","",8,15,0,0,0,0,0,
  "Face down on the mat, arms reaching forward. Lift chest, arms and legs a little off the floor, pause for 2 seconds, lower.","Pause for 5 seconds"),
 ("wall_sit","Wall sit","legs","Quads","time","",20,60,0,0,0,0,0,
  "Back flat against a wall, slide down until your thighs are level with the floor and knees are over ankles. Hold. Log seconds held.","Hold a plate on your thighs"),
 # ---- unlocked by a kettlebell ----
 ("kb_swing","Kettlebell swing","hinge","Glutes, hamstrings, cardio","kb","",10,20,0,0,12,8,0,
  "Feet wider than hips. Hike the kettlebell back between your legs with a flat back, then snap your hips forward so it floats to chest height. Arms stay loose: the hips do the work.",""),
 ("kb_goblet_squat","Kettlebell goblet squat","squat","Quads, glutes, core","kb","",8,12,0,0,12,8,0,
  "Hold the kettlebell by the horns against your chest. Squat down between your knees with a tall chest, then stand.",""),
 ("kb_deadlift","Kettlebell deadlift","hinge","Glutes, hamstrings","kb","",8,15,0,0,16,8,0,
  "Kettlebell on the floor between your feet. Push hips back, grip it with a flat back, then stand tall by driving the hips forward. Lower the same way.",""),
 ("kb_press","Kettlebell press","vpush","Shoulders, triceps","kb","",6,10,0,0,8,6,1,
  "Kettlebell resting on the back of your forearm at shoulder height. Press straight overhead, lower under control. All reps one arm, then switch.",""),
 ("kb_row","Kettlebell row","pull","Lats, upper back","kb","bench",8,12,0,0,12,8,1,
  "One hand on the bench, back flat. Pull the kettlebell to your hip, lower fully. All reps one side, then switch.",""),
 ("band_pulldown","Band lat pulldown","pull","Lats, biceps","band","bands,rack",10,15,0,0,0,0,0,
  "Loop the band over the top of the rack and kneel underneath, holding an end in each hand with arms reaching up. Pull your elbows down to your sides, squeeze your shoulder blades together, and let the band take your arms back up slowly. The home stand-in for pull-ups.",""),
 # The park's kettlebell station: a 6 kg and a 9 kg kettlebell that slide up and down upright rails, so they only move vertically.
 ("pk_squat","Park kettlebell squat","squat","Quads, glutes","pkb","park_kb",10,15,0,0,9,6,0,
  "Stand close to the rail and hold the kettlebell at your chest with both hands. Sit down between your hips, knees tracking over your toes, chest up, then drive up. The rail keeps the kettlebell moving straight up and down, so stay close to it.",""),
 ("pk_deadlift","Park kettlebell deadlift","hinge","Glutes, hamstrings","pkb","park_kb",10,15,0,0,9,6,0,
  "Stand over the kettlebell at the bottom of the rail, feet either side. Push your hips back with a flat back and grip the handle with both hands. Stand tall by driving your hips forward, then lower under control.",""),
 ("pk_press","Park kettlebell press","vpush","Shoulders, triceps","pkb","park_kb",8,12,0,0,9,6,1,
  "Stand side-on to the rail with the kettlebell at shoulder height in one hand. Press it straight up the rail until your arm is straight, without leaning back, then lower slowly. All reps one arm, then the other.",""),
 ("pk_row","Park kettlebell row","pull","Lats, upper back","pkb","park_kb",10,15,0,0,9,6,1,
  "Hinge forward with a flat back beside the rail, free hand on your thigh. Pull the kettlebell up towards your hip, elbow close to your body, pause, lower fully. All reps one arm, then the other.",""),
 ("pk_thruster","Park kettlebell squat to press","squat","Quads, glutes, shoulders","pkb","park_kb",8,12,0,0,6,6,0,
  "Hold the kettlebell at your chest with both hands. Squat down, then drive up and carry on pushing it up the rail until your arms are straight overhead. Lower it to your chest as you sink into the next squat.",""),
 ("pk_tri","Park kettlebell triceps extension","arms","Triceps","pkb","park_kb",10,15,0,0,6,6,0,
  "Stand with your back to the rail, holding the kettlebell in both hands behind your head, elbows pointing up. Straighten your arms to push it up the rail, then lower it slowly behind your head. Keep your elbows in.",""),
 ("pk_lunge","Park kettlebell overhead lunge","squat","Quads, glutes, core","pkb","park_kb",6,10,0,0,6,6,1,
  "Hold the kettlebell overhead on the rail with one arm straight. Step back and lower your back knee towards the ground, keeping the arm up and your chest tall, then stand. The hardest move on the station: start with the 6 kg. All reps one side, then the other.",""),
 # The rest of the park's machines.
 ("psq_squat","Park machine squat","squat","Quads, glutes","psq","park_squat",10,15,0,0,20,10,0,
  "Set the weight on the machine first. Stand on the raised platform with your shoulders under the pads, feet shoulder width. Sit down between your hips as deep as you can keep your heels down and back flat: the platform lets you go lower than on flat ground. Drive up without locking your knees hard.",""),
 ("park_knee_raise","Knee raise (park station)","core","Abs, hip flexors","body","park_knee",8,15,0,0,0,0,0,
  "Back against the pad, forearms on the rests, shoulders pressed down away from your ears. Pull your knees up towards your chest without swinging, pause, lower slowly. Straight legs make it harder.",""),
 ("park_situp","Sit-up (park bench)","core","Abs, hip flexors","body","park_situp",8,15,0,0,0,0,0,
  "Hook your feet under the pads, knees bent, arms across your chest. Curl up one vertebra at a time until your chest reaches your thighs, then lower slowly. Do not yank on your neck.",""),
 ("park_runner","Free Runner (park cross-trainer)","cardio","Quads, glutes, cardio","time","park_runner",180,600,0,0,0,0,0,
  "Hold the handles and stride smoothly, pushing and pulling with your arms as your legs move. Easy pace for a warm-up; harder for cardio. Log the seconds.",""),
 ("park_armbike","Arm bike (park)","cardio","Shoulders, biceps, cardio","time","park_armbike",120,300,0,0,0,0,0,
  "Sit or stand square to it and turn the handles in smooth circles, shoulders down. Swap direction halfway. A good upper-body warm-up before pull-ups and dips. Log the seconds.",""),
 ("park_spinner","Tai chi spinner (park)","shoulders","Shoulders, upper back","time","park_spinner",30,90,0,0,0,0,0,
  "Stand facing the wheel with a hand on the grip. Turn it in slow, full circles, letting your shoulder and upper back open up. Same time each direction and each arm. Mobility, not strength: keep it smooth.",""),
 ("park_balance","Hanging balance board (park)","core","Core, calves","time","park_balance",30,90,0,0,0,0,0,
  "Step onto the board holding the frame, then stand tall with knees soft and let go once you are steady. Keep it as still as you can. Harder: close your eyes for a few seconds, or squat slowly. Log the seconds held.",""),
 ("kb_halo","Kettlebell halo","shoulders","Shoulders, upper back, core","kb","",8,12,0,0,8,4,1,
  "Hold the kettlebell upside down by the sides of the handle, at chest height. Circle it slowly round your head, keeping it close and your ribs down, then back to the chest. Switch direction every rep: one circle clockwise, the next anticlockwise. A set of 10 is 5 each way, logged as one set. Start light: it is a mobility move as much as a strength one.",""),
 ("kb_carry","Farmer carry","core","Grip, core, shoulders","db2","",20,60,0,0,12,8,0,
  "Pick the kettlebell up in one hand, stand tall without leaning, and walk slowly. Count the seconds as reps, then switch hands.",""),
 # ---- unlocked by resistance bands ----
 ("band_pull_apart","Band pull-apart","shoulders","Rear shoulders, upper back","band","bands",12,20,0,0,0,0,0,
  "Hold a band out in front at chest height, arms straight. Pull it apart until it touches your chest, squeezing the shoulder blades. Return slowly.","Use a thicker band or hold it narrower"),
 ("band_face_pull","Band face pull","shoulders","Rear shoulders, upper back","band","bands,rack",12,20,0,0,0,0,0,
  "Loop the band round a rack upright at face height. Pull it towards your face, elbows high and wide, hands finishing beside your ears.","Step further back or use a thicker band"),
 ("band_pushdown","Band triceps pushdown","arms","Triceps","band","bands,rack",12,20,0,0,0,0,0,
  "Loop the band over the top of the rack. Elbows pinned to your sides, push your hands down until your arms are straight, return slowly.","Use a thicker band"),
 ("band_curl","Band curl","arms","Biceps","band","bands",12,20,0,0,0,0,0,
  "Stand on the band and hold the ends. Curl up with elbows pinned, lower slowly.","Stand wider on the band or use a thicker one"),
 ("band_pullup","Band-assisted pull-up","pull","Lats, biceps","band","bands,pullup_bar",4,10,0,0,0,0,0,
  "Loop a band over the bar and put a knee or foot in it. Pull your chest to the bar, lower all the way. The band helps most at the bottom.","Use a thinner band, then none"),
 # --- muscles the plan was reaching least: calves, hamstrings, lower back, forearms
 ("db_calf_raise","Dumbbell calf raise","legs","Calves","db2","",10,20,0,0,9.5,4.5,0,
  "Stand with a dumbbell in each hand by your sides, feet hip-width apart. Rise onto your toes as high as you can, pause for a second, lower slowly until your heels touch. Stand with the balls of your feet on a plate for more range.",""),
 ("seated_calf_raise","Seated calf raise","legs","Calves","db2","bench",12,20,0,0,9.5,4.5,0,
  "Sit on the bench with feet flat and knees over ankles. Stand a dumbbell upright on each knee and hold it steady. Lift your heels as high as you can, pause, lower slowly. Works the lower part of the calf that standing raises reach less.",""),
 ("single_leg_rdl","Single-leg Romanian deadlift","hinge","Hamstrings, glutes","db1","",8,12,0,0,7,4.5,0,
  "Hold one dumbbell in the hand opposite your standing leg. Soft knee, push your hips back and let the free leg rise behind you as your chest tips forward, back flat. Stop when you feel the hamstring stretch, then stand. Touch a wall or the rack with your free hand if you wobble. All reps on one leg, then the other.",""),
 ("ham_walkout","Hamstring walkout","hinge","Hamstrings, glutes","body","",5,10,0,0,0,0,0,
  "Lie on your back, knees bent, and lift your hips into a bridge. Keeping the hips up, walk your heels away in small steps until your legs are nearly straight, then walk them back. That is one rep. Stop short if your hips start to drop.","Walk further out, or pause at the far end"),
 ("good_morning","Good morning","hinge","Lower back, hamstrings, glutes","barbell","rack",8,12,1,0,10,7.7,0,
  "Bar across the upper back as for a squat, hands just wider than shoulders, feet hip-width apart. Soft knees. Push your hips back and tip your chest forward with a flat back until you feel your hamstrings stretch, then stand by driving the hips forward. Keep it light: this is about control, not load.",""),
 ("db_wrist_curl","Dumbbell wrist curl","arms","Forearms","db2","bench",12,20,0,0,4.5,2,0,
  "Sit on the bench, forearms resting along your thighs, palms up, wrists just past your knees. Let the dumbbells roll down towards your fingertips, then curl your wrists up as far as they go. Only the wrists move. Use a light weight.",""),
 ("dead_hang","Dead hang (park bar)","pull","Forearms, grip, shoulders","time","pullup_bar",10,45,0,0,0,0,0,
  "Hang from the pull-up bar with hands shoulder-width apart, palms facing away, thumbs wrapped. Arms straight, shoulders pulled slightly down away from your ears. Hold. Log the seconds.","Hang from one hand at a time for half the time each"),
]

# ---- gym machines and cables. load: mach (weight-stack or plate machine) | cable (cable column)
E += [
 ("leg_press","Leg press","squat","Quads, glutes","mach","gym_leg_press",8,12,0,0,60,40,0,
  "Sit back in the seat with your feet shoulder width in the middle of the plate. Release the catches, lower the plate until your knees are at about 90 degrees with your lower back still on the pad, then press back up without locking the knees hard. Put the catches back before you get out.",""),
 ("leg_ext","Leg extension","legs","Quads","mach","gym_leg_ext",10,15,0,0,25,15,0,
  "Set the back pad so your knees line up with the machine's pivot and the roller sits just above your ankles. Straighten your legs, pause for a second at the top, lower slowly.",""),
 ("leg_curl","Leg curl","legs","Hamstrings","mach","gym_leg_curl",10,15,0,0,25,15,0,
  "Seated or lying, with the roller just above your heels and your knees in line with the pivot. Curl your heels towards your backside, pause, lower slowly. Keep your hips down on the pad.",""),
 ("hip_abduction","Hip abduction machine","legs","Glutes","mach","gym_hip",12,15,0,0,30,25,0,
  "Sit tall with the pads on the outside of your knees. Push your knees apart as far as they go, pause, bring them back slowly without letting the weights touch down.",""),
 ("chest_press_m","Chest press machine","push","Chest, triceps, front shoulders","mach","gym_chest_press",8,12,0,0,30,15,0,
  "Set the seat so the handles are level with the middle of your chest. Shoulder blades back against the pad, press the handles forward until your arms are nearly straight, return slowly until your hands are beside your chest.",""),
 ("pec_deck","Pec deck fly","chest","Chest","mach","gym_pec_deck",10,15,0,0,25,15,0,
  "Seat set so your hands are at chest height, a slight bend in the elbows. Bring the handles together in front of your chest in a wide hugging arc, squeeze, open slowly until you feel a stretch.",""),
 ("shoulder_press_m","Shoulder press machine","vpush","Shoulders, triceps","mach","gym_shoulder_press",8,12,0,0,20,10,0,
  "Seat set so the handles start at ear height. Back against the pad, press overhead until your arms are nearly straight, lower to ear height. Do not arch your lower back off the pad.",""),
 ("lat_pulldown","Lat pulldown","pull","Lats, biceps","mach","gym_pulldown",8,12,0,0,35,20,0,
  "Grip the bar just wider than your shoulders, palms away, thighs locked under the pads. Lean back slightly and pull the bar to your upper chest, elbows driving down to your sides. Let it rise under control until your arms are straight.",""),
 ("cable_row","Seated cable row","pull","Upper back, lats, biceps","mach","gym_row",8,12,0,0,35,20,0,
  "Feet on the plates, knees slightly bent, sit tall. Pull the handle to your lower ribs, squeezing the shoulder blades together, then let your arms go straight again. Your body stays upright: no rocking back and forth.",""),
 ("cable_fly","Cable fly","chest","Chest","cable","gym_cables",10,15,0,0,7.5,5,0,
  "Pulleys at shoulder height, one handle in each hand, one foot forward. With a slight bend in the elbows, bring your hands together in front of your chest in a wide arc, squeeze, open slowly. The weight shown is for each side.",""),
 ("tri_pushdown","Triceps pushdown","arms","Triceps","cable","gym_cables",10,15,0,0,15,7.5,0,
  "Pulley at the top, rope or short bar. Elbows pinned to your sides, push down until your arms are straight, return until your forearms are just above level. Only the forearms move.",""),
 ("cable_curl","Cable curl","arms","Biceps","cable","gym_cables",10,15,0,0,12.5,7.5,0,
  "Pulley at the bottom, short bar, palms up. Elbows pinned to your sides, curl the bar to your shoulders, lower slowly all the way.",""),
 ("face_pull","Face pull","shoulders","Rear shoulders, upper back","cable","gym_cables",12,15,0,0,12.5,7.5,0,
  "Pulley at head height with the rope. Pull the rope towards your eyes, elbows high and wide, hands finishing beside your ears. Pause, return slowly. Keep it light.",""),
 ("cable_lateral","Cable lateral raise","shoulders","Side shoulders","cable","gym_cables",12,15,0,0,5,2.5,1,
  "Pulley at the bottom, stand side-on and hold the handle in the far hand. Raise your arm out to the side to shoulder height with a slight elbow bend, lower slowly. All reps one side, then the other.",""),
 ("cable_crunch","Cable crunch","core","Abs","cable","gym_cables",10,15,0,0,20,10,0,
  "Kneel facing the column with the rope held beside your head. Curl your ribs down towards your hips, rounding your back, then return slowly. The hips stay still: the movement is all in the middle.",""),
 ("back_ext","Back extension","hinge","Lower back, glutes, hamstrings","body","gym_back_ext",8,15,1,0,0,0,0,
  "Hips on the pad, heels hooked, arms across your chest. Bend forward at the hips with a flat back, then raise your body until it is in a straight line with your legs. Do not lean back past straight.","Hold a weight plate against your chest"),
]

# ---- cardio. load: cardio (logged in minutes). Steady effort: breathing hard but able to speak in short sentences.
E += [
 ("c_treadmill","Treadmill","cardio","Cardio, legs","cardio","gym_treadmill",10,20,0,0,0,0,0,
  "Brisk walk, jog or run. Raising the slope makes a walk much harder without the pounding of running. Clip the safety cord on.",""),
 ("c_bike","Exercise bike","cardio","Cardio, legs","cardio","gym_bike",10,20,0,0,0,0,0,
  "Seat height so your knee is slightly bent at the bottom of the pedal stroke. Steady pedalling at a resistance that has you breathing hard.",""),
 ("c_rower","Rowing machine","cardio","Cardio, legs, back","cardio","gym_rower",10,20,0,0,0,0,0,
  "Push with the legs first, then lean back slightly, then pull the handle to your lower ribs. Return in the opposite order: arms, body, legs. Smooth, not jerky.",""),
 ("c_xtrainer","Cross-trainer","cardio","Cardio, legs","cardio","gym_xtrainer",10,20,0,0,0,0,0,
  "Stand tall, push and pull the handles as your legs stride. Easy on the joints. Raise the resistance rather than bouncing faster.",""),
 ("c_stairs","Stair climber","cardio","Cardio, legs","cardio","gym_stairs",10,20,0,0,0,0,0,
  "Step at a steady pace with your whole foot on each step. Rest your hands lightly on the rails: leaning your weight on them makes it much easier.",""),
 ("c_walk","Brisk walk outdoors","cardio","Cardio, legs","cardio","",10,20,0,0,0,0,0,
  "Walk fast enough that you are warm and breathing harder than normal. Hills count double.",""),
 ("c_run","Run outdoors","cardio","Cardio, legs","cardio","",10,20,0,0,0,0,0,
  "An easy pace you could keep up while talking. New to running: jog for a minute, walk for a minute, and repeat.",""),
 ("c_cycle","Bike ride","cardio","Cardio, legs","cardio","bicycle",10,20,0,0,0,0,0,
  "A steady ride at an effort that has you breathing hard. Log the minutes you were pedalling.",""),
 ("c_march","High-knee march","cardio","Cardio, legs","cardio","",10,20,0,0,0,0,0,
  "March on the spot, knees up to hip height, arms pumping. Quiet and easy on the joints. Speed it up into a jog on the spot to make it harder.",""),
 ("c_jacks","Star jumps","cardio","Cardio, legs","cardio","",10,20,0,0,0,0,0,
  "Jump your feet wide as your arms go overhead, then back together. Go for 40 seconds, rest for 20, and repeat. Too jumpy: step one foot out at a time instead.",""),
 ("c_steps","Step-ups","cardio","Cardio, legs","cardio","",10,20,0,0,0,0,0,
  "Use the bottom stair or a low, solid step. Up with one foot, up with the other, down, down. Swap the leading leg every minute.",""),
 ("c_boxing","Shadow boxing","cardio","Cardio, shoulders","cardio","",10,20,0,0,0,0,0,
  "Feet staggered, hands up by your chin. Throw straight punches and hooks at the air, snapping each hand back. Go for a minute, rest for 30 seconds, and repeat. Can be done seated.",""),
 ("c_park_runner","Park cross-trainer","cardio","Cardio, legs","cardio","park_runner",10,20,0,0,0,0,0,
  "Stride on the Free Runner, pushing and pulling the handles. There is no resistance to set, so go faster or take longer strides to work harder.",""),
 ("c_park_armbike","Park arm bike","cardio","Cardio, shoulders","cardio","park_armbike",10,20,0,0,0,0,0,
  "Turn the handles in smooth circles, changing direction every minute.",""),
]

# (key, label, whether an install from before the setup screens had it). A fresh install starts with nothing ticked.
GEAR = [("rack","Bench press / squat rack",1), ("safeties","Rack has safety bars that would catch a failed rep",0),
        ("bench","Bench",1), ("pullup_bar","Pull-up bar",1),
        ("dip_bars","Dip bars",1), ("bands","Resistance bands",0),
        ("roller","Foam roller",1), ("pullup_home","Pull-up bar at home",0), ("dips_home","Dip bars at home",0),
        ("pullup_park","Pull-up bar at the park",1), ("dips_park","Dip bars at the park",1),
        ("park_kb","Park kettlebell station (6 kg and 9 kg kettlebells on upright rails)",1),
        ("park_squat","Park squat machine (5 to 40 kg, raised platform)",1), ("park_knee","Park knee-raise station",1), ("park_situp","Park sit-up bench",1),
        ("park_runner","Park Free Runner (cross-trainer)",1), ("park_armbike","Park arm bike",1), ("park_spinner","Park tai chi spinner",1), ("park_balance","Park hanging balance board",1),
        ("bicycle","A bicycle",0)]

# What a gym can have. Nothing is assumed: the first gym session asks what is there (kv gym_set marks that it has been answered).
GYM = [("gym_rack","Squat rack or power rack"), ("gym_bench","Benches (flat and adjustable)"), ("gym_barbell","Barbells and plates"), ("gym_db","Dumbbell rack"),
       ("gym_kb","Kettlebells"), ("gym_cables","Cable columns"), ("gym_pulldown","Lat pulldown"), ("gym_row","Seated cable row"), ("gym_chest_press","Chest press machine"),
       ("gym_pec_deck","Pec deck"), ("gym_shoulder_press","Shoulder press machine"), ("gym_leg_press","Leg press"), ("gym_leg_ext","Leg extension"), ("gym_leg_curl","Leg curl"),
       ("gym_hip","Hip abduction machine"), ("gym_back_ext","Back extension bench"), ("gym_pullup","Pull-up bar"), ("gym_dips","Dip bars"),
       ("gym_treadmill","Treadmill"), ("gym_bike","Exercise bike"), ("gym_rower","Rowing machine"), ("gym_xtrainer","Cross-trainer"), ("gym_stairs","Stair climber")]


# Grip, hand width and elbow position, where it matters. These replace the shorter text above.
CUES = {
 "back_squat": "Bar across the muscle of your upper back, not on the neck. Hands just outside your shoulders, as close in as is comfortable, thumbs wrapped round the bar, elbows pointing down. Feet shoulder width. Sit down between your hips, knees tracking over toes, chest up. Go as deep as you can keep your heels down and back flat, then drive up.",
 "rdl": "Stand holding the bar at your thighs, hands shoulder-width apart just outside your legs, palms facing you, thumbs wrapped. Push your hips back with a slight knee bend and slide the bar down your legs, back flat. Stop at mid-shin or when your hamstrings are tight, then squeeze glutes to stand.",
 "bench_press": "Eyes under the bar, shoulder blades pinched back and down, feet planted. Grip a little wider than your shoulders, so your forearms are upright when the bar is on your chest, with thumbs wrapped right round the bar. Lower to the lower chest with your elbows about 45 degrees out from your sides: halfway between brushing your ribs and flared straight out. Press up and slightly back.",
 "close_grip_bench": "Bench press with hands shoulder-width apart (no closer: it strains the wrists) and thumbs wrapped round the bar. Keep your elbows tucked, about 20 to 30 degrees out from your sides, lower to the lower chest, press up.",
 "db_bench": "Flat bench, dumbbells over the chest, palms facing your feet. Lower with your elbows about 45 degrees out from your sides until your upper arms are just below the bench line, then press up. If a rep fails, drop the dumbbells to the sides.",
 "incline_db_press": "Bench at about 30 degrees, palms facing your feet. Lower the dumbbells to the outside of your upper chest with elbows about 45 degrees out from your sides, then press up.",
 "floor_press": "Lie on the mat with knees bent, palms facing your feet. Press the dumbbells up, then lower with elbows about 45 degrees out from your sides until your upper arms rest on the floor. Pause, press again. Safe to push hard: the floor stops the weight.",
 "pushup": "Hands just wider than shoulders, body in one straight line. Lower the chest to the floor with your elbows about 45 degrees out from your sides, not flared straight out, and press up. Too hard: put your hands on the bench.",
 "ohp": "Standing, bar at the collarbone, glutes and abs tight. Hands just outside your shoulders so your forearms are upright, thumbs wrapped round the bar, elbows a little in front of it. Press straight up, moving your head through once the bar passes, and finish with the bar over mid-foot.",
 "db_shoulder_press": "Bench upright, dumbbells at ear height, palms facing forward, elbows slightly in front of your body. Press overhead without arching the lower back.",
 "bb_row": "Hinge forward to about 45 degrees with a flat back. Hold the bar just wider than your shoulders, palms facing you. Pull it to your lower ribs with elbows about 45 degrees out from your sides, pause, lower under control. No jerking from the hips. Thumbs can go round the bar, or over the top alongside your fingers: some people feel their back more that way, but the grip tires sooner.",
 "db_row": "One hand on the bench, feet on the floor, back flat. Hold the dumbbell with your palm facing in. Pull it to your hip, elbow close to the body, lower fully. All reps one side, then switch.",
 "pullup": "Hang with hands just wider than shoulders, palms facing away, thumbs round the bar or over the top with your fingers, whichever feels more secure. Pull your chest to the bar, lower all the way. Can't do one yet: jump to the top and lower as slowly as you can (count those as reps).",
 "hang_knee_raise": "Hang from the bar with hands shoulder-width apart, palms facing away. Pull your knees to your chest without swinging, lower slowly.",
 "dips": "Hands on the bars beside your hips, palms facing in. Support yourself on straight arms, lean slightly forward, lower until your upper arms are parallel to the floor with elbows pointing back, press up. Too hard: jump up and lower slowly.",
 "ez_curl": "Hold the inner angled grips with palms up, hands about shoulder-width apart. Elbows pinned to your sides. Curl the bar up without swinging, lower slowly for 2 to 3 seconds.",
 "ez_reverse_curl": "Hold the angled grips with palms facing down, hands about shoulder-width apart, thumbs wrapped. Curl the bar up keeping the elbows pinned, lower slowly. Use less weight than a normal curl.",
 "skullcrusher": "Lying on the bench, hold the inner angled grips with thumbs wrapped round the bar (it is over your face) and arms straight over your forehead. Bend only at the elbows, keeping them pointing at the ceiling and not flaring out, to lower the bar just behind your head, then straighten.",
 "bb_glute_bridge": "Sit on the mat and roll the bar over your hips (fold the mat or a towel under the bar). Lie back, knees bent, a hand on the bar either side of your hips to keep it steady, and drive through your heels to lift the hips. Squeeze at the top, lower under control.",
 "kb_swing": "Feet wider than hips, both hands on the handle, palms facing you. Hike the kettlebell back between your legs with a flat back, then snap your hips forward so it floats to chest height. Arms stay loose: the hips do the work.",
 "band_curl": "Stand on the band and hold the ends with palms up. Curl up with elbows pinned, lower slowly.",
 "band_pushdown": "Loop the band over the top of the rack and hold an end in each hand, palms facing down. Elbows pinned to your sides, push your hands down until your arms are straight, return slowly.",
 "chest_row": "Bench halfway up. Lie chest-down on it with your knees or feet on the floor behind you and the dumbbells hanging straight down, palms facing each other. Pull your elbows up and back, squeeze the shoulder blades, lower fully. The bench carries your body, so the lower back gets a rest.",
 "kb_carry": "Hold a dumbbell in each hand by your sides, palms facing in. Stand tall without leaning and walk slowly, or march on the spot if space is tight. Count the seconds as reps. With a kettlebell, carry it in one hand and swap hands halfway.",
}
# per_side: 1 = sides alternate inside a set (reps are counted each side); 2 = all of one side, then the other, logged as separate left and right rows.
ONE_SIDE_THEN_OTHER = {"single_leg_rdl", "db_row", "kb_row", "kb_press", "split_squat", "reverse_lunge", "side_plank", "pk_press", "pk_row", "pk_lunge", "cable_lateral"}
E = [e[:12] + (2 if e[0] in ONE_SIDE_THEN_OTHER else 1 if e[12] else 0, CUES.get(e[0], e[13])) + e[14:] for e in E]

# Where the bench's backrest goes for each exercise that lies or sits on it: degrees up from flat.
BENCH = dict(bench_press=0, close_grip_bench=0, db_bench=0, db_fly=0, db_pullover=0, skullcrusher=0, db_row=0, kb_row=0,
             incline_db_press=30, incline_db_fly=30, incline_db_curl=45, chest_row=45, incline_y_raise=45,
             db_shoulder_press=90, seated_db_curl=90, seated_oh_tri_ext=90)


def run():
    for i, e in enumerate(E):
        if one("SELECT id FROM exercises WHERE slug=?", (e[0],)):
            x("UPDATE exercises SET name=?,grp=?,muscles=?,load=?,needs=?,lo=?,hi=?,spine=?,solo=?,start_m=?,start_f=?,per_side=?,cues=?,harder=? WHERE slug=?", e[1:] + (e[0],))
        else:
            x("INSERT INTO exercises(slug,name,grp,muscles,load,needs,lo,hi,spine,solo,start_m,start_f,per_side,cues,harder) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", e)
    fresh = not one("SELECT v FROM kv WHERE k='seeded'")   # a new install: nothing is assumed, the setup screens ask
    for k, label, have in GEAR:
        if not one("SELECT key FROM gear WHERE key=?", (k,)):
            x("INSERT INTO gear VALUES(?,?,?)", (k, label, 0 if fresh else have))
        else:
            x("UPDATE gear SET label=? WHERE key=?", (label, k))
    for k, label in GYM:
        if not one("SELECT key FROM gear WHERE key=?", (k,)):
            x("INSERT INTO gear VALUES(?,?,0)", (k, label))
    if not fresh:   # an older install said "pull-up bar" and meant the one at the park
        for bar, park, home in (("pullup_bar", "pullup_park", "pullup_home"), ("dip_bars", "dips_park", "dips_home")):
            have = one("SELECT have FROM gear WHERE key=?", (bar,))["have"]
            if not one("SELECT 1 FROM kv WHERE k=?", ("split_" + bar,)):
                x("UPDATE gear SET have=? WHERE key=?", (have, park))
    for bar in ("pullup_bar", "dip_bars"):
        x("INSERT OR REPLACE INTO kv VALUES(?,'1')", ("split_" + bar,))
    if fresh and os.environ.get("SPOTTER_EXAMPLE_KIT"):   # for trying the app out, or for tests: a small home gym already filled in
        for b in [("155cm straight bar","barbell",7.7,1,None), ("120cm straight bar","barbell",6,1,None),
                  ("120cm EZ curl bar","ez",5,1,None), ("Dumbbell bar","dumbbell",2,2,5)]:
            x("INSERT INTO bars(name,kind,weight,count,max_plate) VALUES(?,?,?,?,?)", b)
        for w, c in [(20,2),(5,4),(2.5,4),(1.25,4)]:
            x("INSERT INTO plates(weight,count) VALUES(?,?)", (w, c))
        for k, _, have in GEAR:
            x("UPDATE gear SET have=? WHERE key=?", (have, k))
        for k, v in (("space_w", "2.2"), ("space_l", "3.8"), ("space_open", "1")):
            x("INSERT OR REPLACE INTO kv VALUES(?,?)", (k, v))
    if fresh:
        x("INSERT INTO kv VALUES('seeded','1')")

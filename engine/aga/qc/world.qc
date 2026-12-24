/* SPDX-License-Identifier: GPL-2.0-or-later
 * AmiWind scene-walk rules. No original Quake game rules or assets.
 */
void(entity e, vector o) setorigin = #2;
void(entity e, string m) setmodel = #3;
void(entity e, vector low, vector high) setsize = #4;
entity(entity start, .string fld, string match) find = #18;
string(string modelname) precache_model = #20;
void(float style, string value) lightstyle = #35;
void(entity e) makestatic = #69;
void(entity e, float channel, string sample, float volume, float attenuation) sound = #8;
void(vector a, vector b, float nomonsters, entity ignore) traceline = #16;
float(vector value) vlen = #12;
void(vector angle) makevectors = #1;
string(string name) precache_sound = #19;
void(entity client, string name, string separator, string text) centerprint = #73;
float() droptofloor = #34;
float(vector value) vectoyaw = #13;
void(vector position, string sample, float volume, float attenuation) ambientsound = #74;
void() changeyaw = #49;
// Builtin #36 is rint; animation indices need floor at #37.
float(float value) floor = #37;
void(entity client, string text) sprint = #24;
.string aw_hull;
.float aw_scale;
.float aw_eye_height;
/* The first-person hands' state, run by the engine (aw_hand_models.c AW_HandsTick; the clips in the image's
 * gfx/hand-anims.txt, FIRST-PERSON-HANDS-IN-C-54): kept as fields for the saves, the torch and the view. */
.float aw_hand_state;
.float aw_hand_goal;
.float aw_torch;
.float aw_hand_started;
.float aw_attack_latched;
.string aw_voice;
.string aw_line;
.float aw_idle_step;
/* An NPC's own idle loop (DANCER-OWN-ANIM-IGNORED-53, tools/npc_anim.py own_idle): COUNT frames of its shared
 * table from BASE (the Suran dancers' dance, idle9 of their own animation file); 0 = the 8 idle frames. */
.float aw_idle_base;
.float aw_idle_count;
.float aw_intro_role;
.float aw_ref;
.float aw_ground_mode; // 0 ground resident; 1 authored airborne/scripted exception
.string aw_source_id;
.float aw_authored_z;
.vector aw_authored_origin;
.float aw_ground_valid;
.vector aw_ground_baked;
.float aw_story_hidden;
.float aw_walk_step;
.float aw_moving;
.float aw_volume;
.float aw_attenuation;
.float aw_next_pose;
.float aw_next_poll;
.float aw_hello_distance;
.float aw_hello_reset;
.float aw_greet_duration;
.float aw_hello_done;
.float aw_hello_polls;
.float aw_face_until;
.float aw_hello_count;
.float aw_manual_count;
.string aw_greeting;       // the conversation greeting of a first meeting (build time, original records)
.string aw_greeting_again; // the one of later talks, when it differs
/* TALK-IGNORED-4S-AFTER-WINDOW-74: the use key's lockout after this speaker's hello line or subtitle (time + 4),
 * per speaker: another person talks at once; the same one is not started over itself */
.float aw_voice_until;
/* A voice bark (aw_anim.c AW_VoiceSay): topic 0 attack, 1 hit, 2 flee, 3 idle; odds in percent. The engine
 * rolls the odds and, for idle lines, checks sight and range (OpenMW Actors::playIdleDialogue). */
float(entity actor, float topic, float odds) aw_bark = #82;
entity aw_player;
/* A manual talk opens with the NPC's conversation greeting (Greeting 0-9 records, OpenMW
 * DialogueManager::startDialogue; pr_cmds.c PF_aw_converse); 0 when it has none, then
 * the hello line below is said as before (the previous method). */
float(entity npc, float again) aw_converse = #83;
/* The voice table (id1/npc-voices.lut, engine aw_glut.c; NPC-GREETINGS-LIBRARY-MUTE-48): every NPC record's voice
 * lines and conversation greeting by the original's rules. aw_glut_prep at spawn: 1 when the record is in it; an
 * NPC placed without its own greeting (library, region and batch-room actors) takes its hello distance from it.
 * aw_glut_say: topic 0 Hello (the others go through aw_bark); 1 when a line was picked, aw_glut_text its text. */
float(entity npc) aw_glut_prep = #84;
float(entity npc, float topic) aw_glut_say = #85;
string() aw_glut_text = #86;
/* Small independent scene policy, not a full original dialogue evaluator. */
void(entity npc, entity listener, float automatic) aw_greet = {
    local float seconds;
    if (!automatic) {
        seconds = aw_converse(npc, npc.aw_manual_count > 0);
        if (seconds > 0) {
            /* startDialogue plays no sound for the greeting: the text alone */
            npc.aw_hello_done = 1;
            npc.aw_hello_polls = 0;
            npc.aw_face_until = time + npc.aw_greet_duration;
            npc.aw_manual_count = npc.aw_manual_count + 1;
            /* TALK-IGNORED-4S-AFTER-WINDOW-74: a conversation window holds no use-key lockout. The window
             * refuses a second open while it is up (aw_dialwin.c AW_DialWindowOpen), and after Goodbye the
             * next use talks at once, as in OpenMW (ActionTalk pushes the dialogue on every activation). An
             * actor without a record never has a window (its row is found by the record, aw_glut.c
             * AW_GlutNpcOf): its greeting was a subtitle (pr_cmds.c PF_aw_converse), held 4 s for this
             * speaker as the hello line below. */
            if (npc.aw_source_id == "") npc.aw_voice_until = time + 4;
            return;
        }
    }
    /* NPC-GREETING-PICK-33: the Hello from the voice table first, for every NPC, town residents too: the first line
     * whose conditions hold now (OpenMW's first match: disposition, Random100, the other run-time conditions); the
     * build-time line of a resident (aw_voice, the previous method) only when the table has none for it */
    if (aw_glut_say(npc,0)) {
        if (aw_glut_text() != "") centerprint(listener,npc.netname,"\n",aw_glut_text());
    } else if (npc.aw_voice != "") {
        sound(npc,2,npc.aw_voice,0.9,1);
        centerprint(listener,npc.netname,"\n",npc.aw_line);
    }
    npc.aw_hello_done = 1;
    npc.aw_hello_polls = 0;
    npc.aw_face_until = time + npc.aw_greet_duration;
    if (automatic) {
        /* no gap across all actors (OpenMW has none): each NPC greets once until the player leaves its reset
         * distance, and one voice at a time per NPC (aw_anim.c speaker_slot) */
        npc.aw_hello_count = npc.aw_hello_count + 1;
    } else {
        npc.aw_manual_count = npc.aw_manual_count + 1;
        npc.aw_voice_until = time + 4;      /* this speaker only (TALK-IGNORED-4S-AFTER-WINDOW-74) */
    }
};
void() aw_npc_idle = {
    local vector delta;
    local float distance;
    self.nextthink = time + 0.125;
    if (!self.aw_moving && time >= self.aw_next_pose) {
        self.frame = self.frame + 1;
        if (self.aw_idle_count > 0) {
            if (self.frame < self.aw_idle_base || self.frame >= self.aw_idle_base + self.aw_idle_count)
                self.frame = self.aw_idle_base;
        } else if (self.frame >= 8) self.frame = 0;
        self.aw_next_pose = time + self.aw_idle_step;
    }
    /* OPENING-SHIP-DOCK-ACTORS-ROLE-EXCLUDED-69: a person with a part in the opening (aw_intro_role) greets and
     * speaks idle lines by its record like anyone (the engine holds both back while an opening line plays,
     * pr_cmds.c); only the use key stays refused for it (aw_interact below), as its own script refuses it in the
     * original (it reads OnActivate and returns). Before, the role ended this think here. */
    if (aw_player == world) return;
    delta = aw_player.origin - self.origin;
    if (time < self.aw_face_until && !(self.aw_intro_role && self.aw_moving)) {   /* never against a scripted walk */
        /* Converted NIF characters face local +Y; Quake yaw zero is +X. */
        self.ideal_yaw = vectoyaw(delta) - 90;
        if (self.ideal_yaw < 0) self.ideal_yaw = self.ideal_yaw + 360;
        changeyaw();
    }
    if (time < self.aw_next_poll) return;
    self.aw_next_poll = time + 0.25;
    distance = vlen(delta);
    /* Idle voice line (OpenMW Actors::playIdleDialogue): fVoiceIdleOdds 10 = 0.6 % a second,
     * within 3000 original units (750), in sight; 0.15 % per 0.25 s poll. */
    if (distance < 750) aw_bark(self,3,0.15);
    if (distance >= self.aw_hello_reset && distance >= self.aw_hello_distance)
        self.aw_hello_done = 0;
    if (self.aw_hello_done || self.aw_hello_distance <= 0 ||
        distance >= self.aw_hello_distance || aw_player.health <= 0 ||
        aw_player.movetype != 3 || aw_player.waterlevel >= 2) {
        self.aw_hello_polls = 0;
        return;
    }
    /* Distance/state rejection precedes the more expensive visibility trace. */
    traceline(self.origin + '0 0 27',aw_player.origin + aw_player.view_ofs,1,self);
    if (trace_fraction < 1) { self.aw_hello_polls = 0; return; }
    self.aw_hello_polls = self.aw_hello_polls + 1;
    if (self.aw_hello_polls >= 2)
        aw_greet(self,aw_player,1);
};
/* All static brushes must be linked before the actor's floor trace. Exported
 * entity order is not a collision guarantee: the port platform may spawn last. */
float(entity actor) aw_npcfloor = #80;
void() aw_npc_floor = {
    aw_npcfloor(self);
    self.solid = 3;
    setsize(self,'-7.32 -7.12 0','7.32 7.12 33.25');
    self.think = aw_npc_idle;
    self.aw_next_pose = time + self.aw_idle_step;
    self.nextthink = time + self.aw_idle_step;
};
void(entity actor) aw_animprep = #81;
void() aw_npc = {
    precache_model(self.model);
    if (self.aw_voice != "") precache_sound(self.aw_voice);
    self.movetype = 0;
    self.solid = 0;
    setmodel(self,self.model);
    aw_animprep(self);   /* animation layout + footstep sounds (docs/ANIMATION.md) */
    aw_glut_prep(self);  /* the voice table's record; the hello distance of an NPC without its own greeting */
    setsize(self,'0 0 0','0 0 0');
    self.think = aw_npc_idle;
    self.yaw_speed = 22.5;
    self.aw_next_pose = time + self.aw_idle_step;
    self.nextthink = time + self.aw_idle_step;
    self.think = aw_npc_floor;
    self.nextthink = time + 0.1;
};
/* Authored dead residents keep the sampled final death pose and never greet. */
void() aw_corpse = {
    precache_model(self.model);
    self.movetype = 0;
    self.solid = 0;
    setmodel(self,self.model);
    setsize(self,'0 0 0','0 0 0');
    self.frame = 0;
};
entity(entity player) aw_npctarget = #79;
void() aw_interact = {
    local entity npc;
    if (self.movetype != 3) return;
    npc = aw_npctarget(self);
    if (npc == world) return;
    /* TALK-IGNORED-4S-AFTER-WINDOW-74: the 4 s after a hello line or a subtitle hold that speaker only; before,
     * one deadline for everyone was read before the target was known, so one person's hello kept another
     * person's window shut */
    if (time < npc.aw_voice_until) return;
    /* an NPC without its own hello line talks when the voice table has its record (a cached lookup) */
    if (npc.classname == "aw_npc" && !npc.aw_intro_role && (npc.aw_voice != "" || aw_glut_prep(npc)))
        aw_greet(npc,self,0);
};
void() worldspawn = {
    precache_model("progs/player.mdl");
    precache_model("progs/v_nord.mdl");
    lightstyle(0,"m");
    /* Light sources (tools/light_sources.py 'source' scheme, LIGHT-STYLES-UNDEFINED-33): 32 steady, 33-36
       flicker, slow flicker, pulse, slow pulse; strings generated from the original's rates (style_strings). */
    lightstyle(33,"jkmliiffhiklkjhgghjigfhhfefgfgjkmliikjkk");
    lightstyle(34,"jjllmlkkiihgfffghiijklmlkjihggffghijjihg");
    lightstyle(35,"jkmlihfeefijlmkigfdehikllkhgedfhjkmlihfe");
    lightstyle(36,"jjllmlkkiihgfedeffhhijklmlkkiihgfedeffhh");
};
void() aw_static = {
    precache_model(self.model);
    self.movetype = 0;
    self.solid = 0;
    setmodel(self,self.model);
    makestatic(self);
};
/* Source aw_scale is validated by PF_makestatic before serialization. */
void() aw_flora = {
    precache_model(self.model);
    self.movetype = 0;
    self.solid = 0;
    setmodel(self, self.model);
    makestatic(self);
};
void() aw_loop = {
    precache_sound(self.aw_voice);
    ambientsound(self.origin,self.aw_voice,self.aw_volume,self.aw_attenuation);
};
void() func_wall = {
    self.movetype = 7;
    self.solid = 4;
    setmodel(self,self.model);
    setorigin(self,self.origin);
};
void() info_player_start = {};
void() StartFrame = {};
void() PlayerPostThink = {};
void() ClientKill = {};
void() ClientConnect = {};
void() ClientDisconnect = {};
void() SetNewParms = {};
void() SetChangeParms = {};
void() main = {};
void() PutClientInServer = {
    local entity start;
    start = find(world,classname,"info_player_start");
    self.movetype = 3;
    self.solid = 3;
    self.flags = 8;
    self.health = 100;
    self.view_ofs = '0 0 13.3';
    if (world.aw_eye_height > 0) self.view_ofs_z = world.aw_eye_height;
    setmodel(self,"progs/player.mdl");
    setsize(self,'-7.32 -7.12 -16.625','7.32 7.12 16.625');
    setorigin(self,start.origin);
    self.angles = start.angles;
    self.fixangle = 1;
    aw_player = self;
};
void() PlayerPreThink = {
    if (self.impulse == 201) { self.impulse = 0; aw_interact(); }
    if (self.button2) {
        /* No swimming up in lava (contents -5, docs/LAVA.md): it is walked on. */
        if (self.waterlevel >= 2 && self.watertype != -5) self.velocity_z = 140;
        else if (self.flags & 512) {
            self.velocity_z = 150;
            self.flags = self.flags - 512;
        }
    }
};
/* Static flames (QC-AW-FLAME-SPAWN-32). The engine reads aw_flame entities
 * straight from the map's entity text into its static-flame table
 * (aw_guard_torch.c), as the light compiler reads light entities. The server
 * still spawns every map entity through this file, so the keys are declared
 * and the entity is removed at once, as id's info_null does: loading prints
 * no "is not a field" or "No spawn function" block per flame. New fields stay
 * at the end so no earlier field moves. */
.float aw_flame_size;
.vector aw_flame_shape;
void(entity e) remove = #15;
void() aw_flame = { remove(self); };
/* World field from id's defs.qc: the texture wad named by worldspawn. */
.string wad;
/* Lava pools (docs/LAVA.md). The engine reads aw_lava entities (origin,
 * _aw_lava_radius: an underscore key, so no edict field) straight from the
 * map's entity text for the rising embers (aw_lava.c); the server removes them
 * at once. The liquid itself is a world brush (CONTENTS_LAVA). */
void() aw_lava = { remove(self); };
/* The rooms' effect rows (EFFECT-ACTIVATORS-DRAWN-72, tools/chim/room_effects.py).
 * The engine reads aw_efx entities (origin, aw_ref, _aw_efx: an underscore key,
 * so no edict field) straight from the room map's entity text for the effect
 * kinds (aw_efx_world.c); the server removes them at once. */
void() aw_efx = { remove(self); };

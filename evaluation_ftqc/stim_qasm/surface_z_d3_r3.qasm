OPENQASM 2.0;
include "qelib1.inc";

qreg q[17];
creg rec[33];

reset q[0];
reset q[2];
reset q[3];
reset q[4];
reset q[6];
reset q[8];
reset q[11];
reset q[13];
reset q[15];
reset q[1];
reset q[5];
reset q[7];
reset q[9];
reset q[10];
reset q[12];
reset q[14];
reset q[16];
barrier q;

h q[1];
h q[7];
h q[12];
h q[16];
barrier q;

cx q[1], q[2];
cx q[12], q[13];
cx q[7], q[8];
cx q[11], q[10];
cx q[6], q[5];
cx q[15], q[14];
barrier q;

cx q[1], q[0];
cx q[12], q[11];
cx q[7], q[6];
cx q[4], q[10];
cx q[2], q[5];
cx q[8], q[14];
barrier q;

cx q[12], q[6];
cx q[7], q[3];
cx q[16], q[15];
cx q[4], q[5];
cx q[13], q[14];
cx q[8], q[9];
barrier q;

cx q[12], q[4];
cx q[7], q[2];
cx q[16], q[13];
cx q[0], q[5];
cx q[6], q[14];
cx q[3], q[9];
barrier q;

h q[1];
h q[7];
h q[12];
h q[16];
barrier q;

measure q[1] -> rec[0]; reset q[1]; // decomposed MR
measure q[5] -> rec[1]; reset q[5]; // decomposed MR
measure q[7] -> rec[2]; reset q[7]; // decomposed MR
measure q[9] -> rec[3]; reset q[9]; // decomposed MR
measure q[10] -> rec[4]; reset q[10]; // decomposed MR
measure q[12] -> rec[5]; reset q[12]; // decomposed MR
measure q[14] -> rec[6]; reset q[14]; // decomposed MR
measure q[16] -> rec[7]; reset q[16]; // decomposed MR
barrier q;

h q[1];
h q[7];
h q[12];
h q[16];
barrier q;

cx q[1], q[2];
cx q[12], q[13];
cx q[7], q[8];
cx q[11], q[10];
cx q[6], q[5];
cx q[15], q[14];
barrier q;

cx q[1], q[0];
cx q[12], q[11];
cx q[7], q[6];
cx q[4], q[10];
cx q[2], q[5];
cx q[8], q[14];
barrier q;

cx q[12], q[6];
cx q[7], q[3];
cx q[16], q[15];
cx q[4], q[5];
cx q[13], q[14];
cx q[8], q[9];
barrier q;

cx q[12], q[4];
cx q[7], q[2];
cx q[16], q[13];
cx q[0], q[5];
cx q[6], q[14];
cx q[3], q[9];
barrier q;

h q[1];
h q[7];
h q[12];
h q[16];
barrier q;

measure q[1] -> rec[8]; reset q[1]; // decomposed MR
measure q[5] -> rec[9]; reset q[5]; // decomposed MR
measure q[7] -> rec[10]; reset q[7]; // decomposed MR
measure q[9] -> rec[11]; reset q[9]; // decomposed MR
measure q[10] -> rec[12]; reset q[10]; // decomposed MR
measure q[12] -> rec[13]; reset q[12]; // decomposed MR
measure q[14] -> rec[14]; reset q[14]; // decomposed MR
measure q[16] -> rec[15]; reset q[16]; // decomposed MR
barrier q;

h q[1];
h q[7];
h q[12];
h q[16];
barrier q;

cx q[1], q[2];
cx q[12], q[13];
cx q[7], q[8];
cx q[11], q[10];
cx q[6], q[5];
cx q[15], q[14];
barrier q;

cx q[1], q[0];
cx q[12], q[11];
cx q[7], q[6];
cx q[4], q[10];
cx q[2], q[5];
cx q[8], q[14];
barrier q;

cx q[12], q[6];
cx q[7], q[3];
cx q[16], q[15];
cx q[4], q[5];
cx q[13], q[14];
cx q[8], q[9];
barrier q;

cx q[12], q[4];
cx q[7], q[2];
cx q[16], q[13];
cx q[0], q[5];
cx q[6], q[14];
cx q[3], q[9];
barrier q;

h q[1];
h q[7];
h q[12];
h q[16];
barrier q;

measure q[1] -> rec[16]; reset q[1]; // decomposed MR
measure q[5] -> rec[17]; reset q[5]; // decomposed MR
measure q[7] -> rec[18]; reset q[7]; // decomposed MR
measure q[9] -> rec[19]; reset q[9]; // decomposed MR
measure q[10] -> rec[20]; reset q[10]; // decomposed MR
measure q[12] -> rec[21]; reset q[12]; // decomposed MR
measure q[14] -> rec[22]; reset q[14]; // decomposed MR
measure q[16] -> rec[23]; reset q[16]; // decomposed MR
measure q[0] -> rec[24];
measure q[2] -> rec[25];
measure q[3] -> rec[26];
measure q[4] -> rec[27];
measure q[6] -> rec[28];
measure q[8] -> rec[29];
measure q[11] -> rec[30];
measure q[13] -> rec[31];
measure q[15] -> rec[32];

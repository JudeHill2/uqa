OPENQASM 2.0;
include "qelib1.inc";

qreg q[49];
creg rec[145];

reset q[0];
reset q[2];
reset q[3];
reset q[5];
reset q[6];
reset q[7];
reset q[9];
reset q[11];
reset q[13];
reset q[15];
reset q[18];
reset q[20];
reset q[22];
reset q[24];
reset q[26];
reset q[27];
reset q[29];
reset q[31];
reset q[33];
reset q[35];
reset q[38];
reset q[40];
reset q[42];
reset q[44];
reset q[46];
reset q[1];
reset q[4];
reset q[8];
reset q[10];
reset q[12];
reset q[14];
reset q[16];
reset q[17];
reset q[19];
reset q[21];
reset q[23];
reset q[25];
reset q[28];
reset q[30];
reset q[32];
reset q[34];
reset q[36];
reset q[37];
reset q[39];
reset q[41];
reset q[43];
reset q[45];
reset q[47];
reset q[48];
barrier q;

h q[1];
h q[4];
h q[10];
h q[14];
h q[19];
h q[23];
h q[30];
h q[34];
h q[39];
h q[43];
h q[47];
h q[48];
barrier q;

cx q[1], q[2];
cx q[19], q[20];
cx q[39], q[40];
cx q[10], q[11];
cx q[30], q[31];
cx q[4], q[5];
cx q[23], q[24];
cx q[43], q[44];
cx q[14], q[15];
cx q[34], q[35];
cx q[18], q[17];
cx q[38], q[37];
cx q[9], q[8];
cx q[29], q[28];
cx q[22], q[21];
cx q[42], q[41];
cx q[13], q[12];
cx q[33], q[32];
cx q[26], q[25];
cx q[46], q[45];
barrier q;

cx q[1], q[0];
cx q[19], q[18];
cx q[39], q[38];
cx q[10], q[9];
cx q[30], q[29];
cx q[4], q[3];
cx q[23], q[22];
cx q[43], q[42];
cx q[14], q[13];
cx q[34], q[33];
cx q[7], q[17];
cx q[27], q[37];
cx q[2], q[8];
cx q[20], q[28];
cx q[11], q[21];
cx q[31], q[41];
cx q[5], q[12];
cx q[24], q[32];
cx q[15], q[25];
cx q[35], q[45];
barrier q;

cx q[19], q[9];
cx q[39], q[29];
cx q[10], q[3];
cx q[30], q[22];
cx q[47], q[42];
cx q[23], q[13];
cx q[43], q[33];
cx q[14], q[6];
cx q[34], q[26];
cx q[48], q[46];
cx q[7], q[8];
cx q[27], q[28];
cx q[20], q[21];
cx q[40], q[41];
cx q[11], q[12];
cx q[31], q[32];
cx q[24], q[25];
cx q[44], q[45];
cx q[15], q[16];
cx q[35], q[36];
barrier q;

cx q[19], q[7];
cx q[39], q[27];
cx q[10], q[2];
cx q[30], q[20];
cx q[47], q[40];
cx q[23], q[11];
cx q[43], q[31];
cx q[14], q[5];
cx q[34], q[24];
cx q[48], q[44];
cx q[0], q[8];
cx q[18], q[28];
cx q[9], q[21];
cx q[29], q[41];
cx q[3], q[12];
cx q[22], q[32];
cx q[13], q[25];
cx q[33], q[45];
cx q[6], q[16];
cx q[26], q[36];
barrier q;

h q[1];
h q[4];
h q[10];
h q[14];
h q[19];
h q[23];
h q[30];
h q[34];
h q[39];
h q[43];
h q[47];
h q[48];
barrier q;

measure q[1] -> rec[0]; reset q[1]; // decomposed MR
measure q[4] -> rec[1]; reset q[4]; // decomposed MR
measure q[8] -> rec[2]; reset q[8]; // decomposed MR
measure q[10] -> rec[3]; reset q[10]; // decomposed MR
measure q[12] -> rec[4]; reset q[12]; // decomposed MR
measure q[14] -> rec[5]; reset q[14]; // decomposed MR
measure q[16] -> rec[6]; reset q[16]; // decomposed MR
measure q[17] -> rec[7]; reset q[17]; // decomposed MR
measure q[19] -> rec[8]; reset q[19]; // decomposed MR
measure q[21] -> rec[9]; reset q[21]; // decomposed MR
measure q[23] -> rec[10]; reset q[23]; // decomposed MR
measure q[25] -> rec[11]; reset q[25]; // decomposed MR
measure q[28] -> rec[12]; reset q[28]; // decomposed MR
measure q[30] -> rec[13]; reset q[30]; // decomposed MR
measure q[32] -> rec[14]; reset q[32]; // decomposed MR
measure q[34] -> rec[15]; reset q[34]; // decomposed MR
measure q[36] -> rec[16]; reset q[36]; // decomposed MR
measure q[37] -> rec[17]; reset q[37]; // decomposed MR
measure q[39] -> rec[18]; reset q[39]; // decomposed MR
measure q[41] -> rec[19]; reset q[41]; // decomposed MR
measure q[43] -> rec[20]; reset q[43]; // decomposed MR
measure q[45] -> rec[21]; reset q[45]; // decomposed MR
measure q[47] -> rec[22]; reset q[47]; // decomposed MR
measure q[48] -> rec[23]; reset q[48]; // decomposed MR
barrier q;

h q[1];
h q[4];
h q[10];
h q[14];
h q[19];
h q[23];
h q[30];
h q[34];
h q[39];
h q[43];
h q[47];
h q[48];
barrier q;

cx q[1], q[2];
cx q[19], q[20];
cx q[39], q[40];
cx q[10], q[11];
cx q[30], q[31];
cx q[4], q[5];
cx q[23], q[24];
cx q[43], q[44];
cx q[14], q[15];
cx q[34], q[35];
cx q[18], q[17];
cx q[38], q[37];
cx q[9], q[8];
cx q[29], q[28];
cx q[22], q[21];
cx q[42], q[41];
cx q[13], q[12];
cx q[33], q[32];
cx q[26], q[25];
cx q[46], q[45];
barrier q;

cx q[1], q[0];
cx q[19], q[18];
cx q[39], q[38];
cx q[10], q[9];
cx q[30], q[29];
cx q[4], q[3];
cx q[23], q[22];
cx q[43], q[42];
cx q[14], q[13];
cx q[34], q[33];
cx q[7], q[17];
cx q[27], q[37];
cx q[2], q[8];
cx q[20], q[28];
cx q[11], q[21];
cx q[31], q[41];
cx q[5], q[12];
cx q[24], q[32];
cx q[15], q[25];
cx q[35], q[45];
barrier q;

cx q[19], q[9];
cx q[39], q[29];
cx q[10], q[3];
cx q[30], q[22];
cx q[47], q[42];
cx q[23], q[13];
cx q[43], q[33];
cx q[14], q[6];
cx q[34], q[26];
cx q[48], q[46];
cx q[7], q[8];
cx q[27], q[28];
cx q[20], q[21];
cx q[40], q[41];
cx q[11], q[12];
cx q[31], q[32];
cx q[24], q[25];
cx q[44], q[45];
cx q[15], q[16];
cx q[35], q[36];
barrier q;

cx q[19], q[7];
cx q[39], q[27];
cx q[10], q[2];
cx q[30], q[20];
cx q[47], q[40];
cx q[23], q[11];
cx q[43], q[31];
cx q[14], q[5];
cx q[34], q[24];
cx q[48], q[44];
cx q[0], q[8];
cx q[18], q[28];
cx q[9], q[21];
cx q[29], q[41];
cx q[3], q[12];
cx q[22], q[32];
cx q[13], q[25];
cx q[33], q[45];
cx q[6], q[16];
cx q[26], q[36];
barrier q;

h q[1];
h q[4];
h q[10];
h q[14];
h q[19];
h q[23];
h q[30];
h q[34];
h q[39];
h q[43];
h q[47];
h q[48];
barrier q;

measure q[1] -> rec[24]; reset q[1]; // decomposed MR
measure q[4] -> rec[25]; reset q[4]; // decomposed MR
measure q[8] -> rec[26]; reset q[8]; // decomposed MR
measure q[10] -> rec[27]; reset q[10]; // decomposed MR
measure q[12] -> rec[28]; reset q[12]; // decomposed MR
measure q[14] -> rec[29]; reset q[14]; // decomposed MR
measure q[16] -> rec[30]; reset q[16]; // decomposed MR
measure q[17] -> rec[31]; reset q[17]; // decomposed MR
measure q[19] -> rec[32]; reset q[19]; // decomposed MR
measure q[21] -> rec[33]; reset q[21]; // decomposed MR
measure q[23] -> rec[34]; reset q[23]; // decomposed MR
measure q[25] -> rec[35]; reset q[25]; // decomposed MR
measure q[28] -> rec[36]; reset q[28]; // decomposed MR
measure q[30] -> rec[37]; reset q[30]; // decomposed MR
measure q[32] -> rec[38]; reset q[32]; // decomposed MR
measure q[34] -> rec[39]; reset q[34]; // decomposed MR
measure q[36] -> rec[40]; reset q[36]; // decomposed MR
measure q[37] -> rec[41]; reset q[37]; // decomposed MR
measure q[39] -> rec[42]; reset q[39]; // decomposed MR
measure q[41] -> rec[43]; reset q[41]; // decomposed MR
measure q[43] -> rec[44]; reset q[43]; // decomposed MR
measure q[45] -> rec[45]; reset q[45]; // decomposed MR
measure q[47] -> rec[46]; reset q[47]; // decomposed MR
measure q[48] -> rec[47]; reset q[48]; // decomposed MR
barrier q;

h q[1];
h q[4];
h q[10];
h q[14];
h q[19];
h q[23];
h q[30];
h q[34];
h q[39];
h q[43];
h q[47];
h q[48];
barrier q;

cx q[1], q[2];
cx q[19], q[20];
cx q[39], q[40];
cx q[10], q[11];
cx q[30], q[31];
cx q[4], q[5];
cx q[23], q[24];
cx q[43], q[44];
cx q[14], q[15];
cx q[34], q[35];
cx q[18], q[17];
cx q[38], q[37];
cx q[9], q[8];
cx q[29], q[28];
cx q[22], q[21];
cx q[42], q[41];
cx q[13], q[12];
cx q[33], q[32];
cx q[26], q[25];
cx q[46], q[45];
barrier q;

cx q[1], q[0];
cx q[19], q[18];
cx q[39], q[38];
cx q[10], q[9];
cx q[30], q[29];
cx q[4], q[3];
cx q[23], q[22];
cx q[43], q[42];
cx q[14], q[13];
cx q[34], q[33];
cx q[7], q[17];
cx q[27], q[37];
cx q[2], q[8];
cx q[20], q[28];
cx q[11], q[21];
cx q[31], q[41];
cx q[5], q[12];
cx q[24], q[32];
cx q[15], q[25];
cx q[35], q[45];
barrier q;

cx q[19], q[9];
cx q[39], q[29];
cx q[10], q[3];
cx q[30], q[22];
cx q[47], q[42];
cx q[23], q[13];
cx q[43], q[33];
cx q[14], q[6];
cx q[34], q[26];
cx q[48], q[46];
cx q[7], q[8];
cx q[27], q[28];
cx q[20], q[21];
cx q[40], q[41];
cx q[11], q[12];
cx q[31], q[32];
cx q[24], q[25];
cx q[44], q[45];
cx q[15], q[16];
cx q[35], q[36];
barrier q;

cx q[19], q[7];
cx q[39], q[27];
cx q[10], q[2];
cx q[30], q[20];
cx q[47], q[40];
cx q[23], q[11];
cx q[43], q[31];
cx q[14], q[5];
cx q[34], q[24];
cx q[48], q[44];
cx q[0], q[8];
cx q[18], q[28];
cx q[9], q[21];
cx q[29], q[41];
cx q[3], q[12];
cx q[22], q[32];
cx q[13], q[25];
cx q[33], q[45];
cx q[6], q[16];
cx q[26], q[36];
barrier q;

h q[1];
h q[4];
h q[10];
h q[14];
h q[19];
h q[23];
h q[30];
h q[34];
h q[39];
h q[43];
h q[47];
h q[48];
barrier q;

measure q[1] -> rec[48]; reset q[1]; // decomposed MR
measure q[4] -> rec[49]; reset q[4]; // decomposed MR
measure q[8] -> rec[50]; reset q[8]; // decomposed MR
measure q[10] -> rec[51]; reset q[10]; // decomposed MR
measure q[12] -> rec[52]; reset q[12]; // decomposed MR
measure q[14] -> rec[53]; reset q[14]; // decomposed MR
measure q[16] -> rec[54]; reset q[16]; // decomposed MR
measure q[17] -> rec[55]; reset q[17]; // decomposed MR
measure q[19] -> rec[56]; reset q[19]; // decomposed MR
measure q[21] -> rec[57]; reset q[21]; // decomposed MR
measure q[23] -> rec[58]; reset q[23]; // decomposed MR
measure q[25] -> rec[59]; reset q[25]; // decomposed MR
measure q[28] -> rec[60]; reset q[28]; // decomposed MR
measure q[30] -> rec[61]; reset q[30]; // decomposed MR
measure q[32] -> rec[62]; reset q[32]; // decomposed MR
measure q[34] -> rec[63]; reset q[34]; // decomposed MR
measure q[36] -> rec[64]; reset q[36]; // decomposed MR
measure q[37] -> rec[65]; reset q[37]; // decomposed MR
measure q[39] -> rec[66]; reset q[39]; // decomposed MR
measure q[41] -> rec[67]; reset q[41]; // decomposed MR
measure q[43] -> rec[68]; reset q[43]; // decomposed MR
measure q[45] -> rec[69]; reset q[45]; // decomposed MR
measure q[47] -> rec[70]; reset q[47]; // decomposed MR
measure q[48] -> rec[71]; reset q[48]; // decomposed MR
barrier q;

h q[1];
h q[4];
h q[10];
h q[14];
h q[19];
h q[23];
h q[30];
h q[34];
h q[39];
h q[43];
h q[47];
h q[48];
barrier q;

cx q[1], q[2];
cx q[19], q[20];
cx q[39], q[40];
cx q[10], q[11];
cx q[30], q[31];
cx q[4], q[5];
cx q[23], q[24];
cx q[43], q[44];
cx q[14], q[15];
cx q[34], q[35];
cx q[18], q[17];
cx q[38], q[37];
cx q[9], q[8];
cx q[29], q[28];
cx q[22], q[21];
cx q[42], q[41];
cx q[13], q[12];
cx q[33], q[32];
cx q[26], q[25];
cx q[46], q[45];
barrier q;

cx q[1], q[0];
cx q[19], q[18];
cx q[39], q[38];
cx q[10], q[9];
cx q[30], q[29];
cx q[4], q[3];
cx q[23], q[22];
cx q[43], q[42];
cx q[14], q[13];
cx q[34], q[33];
cx q[7], q[17];
cx q[27], q[37];
cx q[2], q[8];
cx q[20], q[28];
cx q[11], q[21];
cx q[31], q[41];
cx q[5], q[12];
cx q[24], q[32];
cx q[15], q[25];
cx q[35], q[45];
barrier q;

cx q[19], q[9];
cx q[39], q[29];
cx q[10], q[3];
cx q[30], q[22];
cx q[47], q[42];
cx q[23], q[13];
cx q[43], q[33];
cx q[14], q[6];
cx q[34], q[26];
cx q[48], q[46];
cx q[7], q[8];
cx q[27], q[28];
cx q[20], q[21];
cx q[40], q[41];
cx q[11], q[12];
cx q[31], q[32];
cx q[24], q[25];
cx q[44], q[45];
cx q[15], q[16];
cx q[35], q[36];
barrier q;

cx q[19], q[7];
cx q[39], q[27];
cx q[10], q[2];
cx q[30], q[20];
cx q[47], q[40];
cx q[23], q[11];
cx q[43], q[31];
cx q[14], q[5];
cx q[34], q[24];
cx q[48], q[44];
cx q[0], q[8];
cx q[18], q[28];
cx q[9], q[21];
cx q[29], q[41];
cx q[3], q[12];
cx q[22], q[32];
cx q[13], q[25];
cx q[33], q[45];
cx q[6], q[16];
cx q[26], q[36];
barrier q;

h q[1];
h q[4];
h q[10];
h q[14];
h q[19];
h q[23];
h q[30];
h q[34];
h q[39];
h q[43];
h q[47];
h q[48];
barrier q;

measure q[1] -> rec[72]; reset q[1]; // decomposed MR
measure q[4] -> rec[73]; reset q[4]; // decomposed MR
measure q[8] -> rec[74]; reset q[8]; // decomposed MR
measure q[10] -> rec[75]; reset q[10]; // decomposed MR
measure q[12] -> rec[76]; reset q[12]; // decomposed MR
measure q[14] -> rec[77]; reset q[14]; // decomposed MR
measure q[16] -> rec[78]; reset q[16]; // decomposed MR
measure q[17] -> rec[79]; reset q[17]; // decomposed MR
measure q[19] -> rec[80]; reset q[19]; // decomposed MR
measure q[21] -> rec[81]; reset q[21]; // decomposed MR
measure q[23] -> rec[82]; reset q[23]; // decomposed MR
measure q[25] -> rec[83]; reset q[25]; // decomposed MR
measure q[28] -> rec[84]; reset q[28]; // decomposed MR
measure q[30] -> rec[85]; reset q[30]; // decomposed MR
measure q[32] -> rec[86]; reset q[32]; // decomposed MR
measure q[34] -> rec[87]; reset q[34]; // decomposed MR
measure q[36] -> rec[88]; reset q[36]; // decomposed MR
measure q[37] -> rec[89]; reset q[37]; // decomposed MR
measure q[39] -> rec[90]; reset q[39]; // decomposed MR
measure q[41] -> rec[91]; reset q[41]; // decomposed MR
measure q[43] -> rec[92]; reset q[43]; // decomposed MR
measure q[45] -> rec[93]; reset q[45]; // decomposed MR
measure q[47] -> rec[94]; reset q[47]; // decomposed MR
measure q[48] -> rec[95]; reset q[48]; // decomposed MR
barrier q;

h q[1];
h q[4];
h q[10];
h q[14];
h q[19];
h q[23];
h q[30];
h q[34];
h q[39];
h q[43];
h q[47];
h q[48];
barrier q;

cx q[1], q[2];
cx q[19], q[20];
cx q[39], q[40];
cx q[10], q[11];
cx q[30], q[31];
cx q[4], q[5];
cx q[23], q[24];
cx q[43], q[44];
cx q[14], q[15];
cx q[34], q[35];
cx q[18], q[17];
cx q[38], q[37];
cx q[9], q[8];
cx q[29], q[28];
cx q[22], q[21];
cx q[42], q[41];
cx q[13], q[12];
cx q[33], q[32];
cx q[26], q[25];
cx q[46], q[45];
barrier q;

cx q[1], q[0];
cx q[19], q[18];
cx q[39], q[38];
cx q[10], q[9];
cx q[30], q[29];
cx q[4], q[3];
cx q[23], q[22];
cx q[43], q[42];
cx q[14], q[13];
cx q[34], q[33];
cx q[7], q[17];
cx q[27], q[37];
cx q[2], q[8];
cx q[20], q[28];
cx q[11], q[21];
cx q[31], q[41];
cx q[5], q[12];
cx q[24], q[32];
cx q[15], q[25];
cx q[35], q[45];
barrier q;

cx q[19], q[9];
cx q[39], q[29];
cx q[10], q[3];
cx q[30], q[22];
cx q[47], q[42];
cx q[23], q[13];
cx q[43], q[33];
cx q[14], q[6];
cx q[34], q[26];
cx q[48], q[46];
cx q[7], q[8];
cx q[27], q[28];
cx q[20], q[21];
cx q[40], q[41];
cx q[11], q[12];
cx q[31], q[32];
cx q[24], q[25];
cx q[44], q[45];
cx q[15], q[16];
cx q[35], q[36];
barrier q;

cx q[19], q[7];
cx q[39], q[27];
cx q[10], q[2];
cx q[30], q[20];
cx q[47], q[40];
cx q[23], q[11];
cx q[43], q[31];
cx q[14], q[5];
cx q[34], q[24];
cx q[48], q[44];
cx q[0], q[8];
cx q[18], q[28];
cx q[9], q[21];
cx q[29], q[41];
cx q[3], q[12];
cx q[22], q[32];
cx q[13], q[25];
cx q[33], q[45];
cx q[6], q[16];
cx q[26], q[36];
barrier q;

h q[1];
h q[4];
h q[10];
h q[14];
h q[19];
h q[23];
h q[30];
h q[34];
h q[39];
h q[43];
h q[47];
h q[48];
barrier q;

measure q[1] -> rec[96]; reset q[1]; // decomposed MR
measure q[4] -> rec[97]; reset q[4]; // decomposed MR
measure q[8] -> rec[98]; reset q[8]; // decomposed MR
measure q[10] -> rec[99]; reset q[10]; // decomposed MR
measure q[12] -> rec[100]; reset q[12]; // decomposed MR
measure q[14] -> rec[101]; reset q[14]; // decomposed MR
measure q[16] -> rec[102]; reset q[16]; // decomposed MR
measure q[17] -> rec[103]; reset q[17]; // decomposed MR
measure q[19] -> rec[104]; reset q[19]; // decomposed MR
measure q[21] -> rec[105]; reset q[21]; // decomposed MR
measure q[23] -> rec[106]; reset q[23]; // decomposed MR
measure q[25] -> rec[107]; reset q[25]; // decomposed MR
measure q[28] -> rec[108]; reset q[28]; // decomposed MR
measure q[30] -> rec[109]; reset q[30]; // decomposed MR
measure q[32] -> rec[110]; reset q[32]; // decomposed MR
measure q[34] -> rec[111]; reset q[34]; // decomposed MR
measure q[36] -> rec[112]; reset q[36]; // decomposed MR
measure q[37] -> rec[113]; reset q[37]; // decomposed MR
measure q[39] -> rec[114]; reset q[39]; // decomposed MR
measure q[41] -> rec[115]; reset q[41]; // decomposed MR
measure q[43] -> rec[116]; reset q[43]; // decomposed MR
measure q[45] -> rec[117]; reset q[45]; // decomposed MR
measure q[47] -> rec[118]; reset q[47]; // decomposed MR
measure q[48] -> rec[119]; reset q[48]; // decomposed MR
measure q[0] -> rec[120];
measure q[2] -> rec[121];
measure q[3] -> rec[122];
measure q[5] -> rec[123];
measure q[6] -> rec[124];
measure q[7] -> rec[125];
measure q[9] -> rec[126];
measure q[11] -> rec[127];
measure q[13] -> rec[128];
measure q[15] -> rec[129];
measure q[18] -> rec[130];
measure q[20] -> rec[131];
measure q[22] -> rec[132];
measure q[24] -> rec[133];
measure q[26] -> rec[134];
measure q[27] -> rec[135];
measure q[29] -> rec[136];
measure q[31] -> rec[137];
measure q[33] -> rec[138];
measure q[35] -> rec[139];
measure q[38] -> rec[140];
measure q[40] -> rec[141];
measure q[42] -> rec[142];
measure q[44] -> rec[143];
measure q[46] -> rec[144];

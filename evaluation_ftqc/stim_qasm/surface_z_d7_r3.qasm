OPENQASM 2.0;
include "qelib1.inc";

qreg q[97];
creg rec[193];

reset q[0];
reset q[2];
reset q[3];
reset q[5];
reset q[6];
reset q[8];
reset q[9];
reset q[10];
reset q[12];
reset q[14];
reset q[16];
reset q[18];
reset q[20];
reset q[22];
reset q[25];
reset q[27];
reset q[29];
reset q[31];
reset q[33];
reset q[35];
reset q[37];
reset q[38];
reset q[40];
reset q[42];
reset q[44];
reset q[46];
reset q[48];
reset q[50];
reset q[53];
reset q[55];
reset q[57];
reset q[59];
reset q[61];
reset q[63];
reset q[65];
reset q[66];
reset q[68];
reset q[70];
reset q[72];
reset q[74];
reset q[76];
reset q[78];
reset q[81];
reset q[83];
reset q[85];
reset q[87];
reset q[89];
reset q[91];
reset q[93];
reset q[1];
reset q[4];
reset q[7];
reset q[11];
reset q[13];
reset q[15];
reset q[17];
reset q[19];
reset q[21];
reset q[23];
reset q[24];
reset q[26];
reset q[28];
reset q[30];
reset q[32];
reset q[34];
reset q[36];
reset q[39];
reset q[41];
reset q[43];
reset q[45];
reset q[47];
reset q[49];
reset q[51];
reset q[52];
reset q[54];
reset q[56];
reset q[58];
reset q[60];
reset q[62];
reset q[64];
reset q[67];
reset q[69];
reset q[71];
reset q[73];
reset q[75];
reset q[77];
reset q[79];
reset q[80];
reset q[82];
reset q[84];
reset q[86];
reset q[88];
reset q[90];
reset q[92];
reset q[94];
reset q[95];
reset q[96];
barrier q;

h q[1];
h q[4];
h q[7];
h q[13];
h q[17];
h q[21];
h q[26];
h q[30];
h q[34];
h q[41];
h q[45];
h q[49];
h q[54];
h q[58];
h q[62];
h q[69];
h q[73];
h q[77];
h q[82];
h q[86];
h q[90];
h q[94];
h q[95];
h q[96];
barrier q;

cx q[1], q[2];
cx q[26], q[27];
cx q[54], q[55];
cx q[82], q[83];
cx q[13], q[14];
cx q[41], q[42];
cx q[69], q[70];
cx q[4], q[5];
cx q[30], q[31];
cx q[58], q[59];
cx q[86], q[87];
cx q[17], q[18];
cx q[45], q[46];
cx q[73], q[74];
cx q[7], q[8];
cx q[34], q[35];
cx q[62], q[63];
cx q[90], q[91];
cx q[21], q[22];
cx q[49], q[50];
cx q[77], q[78];
cx q[25], q[24];
cx q[53], q[52];
cx q[81], q[80];
cx q[12], q[11];
cx q[40], q[39];
cx q[68], q[67];
cx q[29], q[28];
cx q[57], q[56];
cx q[85], q[84];
cx q[16], q[15];
cx q[44], q[43];
cx q[72], q[71];
cx q[33], q[32];
cx q[61], q[60];
cx q[89], q[88];
cx q[20], q[19];
cx q[48], q[47];
cx q[76], q[75];
cx q[37], q[36];
cx q[65], q[64];
cx q[93], q[92];
barrier q;

cx q[1], q[0];
cx q[26], q[25];
cx q[54], q[53];
cx q[82], q[81];
cx q[13], q[12];
cx q[41], q[40];
cx q[69], q[68];
cx q[4], q[3];
cx q[30], q[29];
cx q[58], q[57];
cx q[86], q[85];
cx q[17], q[16];
cx q[45], q[44];
cx q[73], q[72];
cx q[7], q[6];
cx q[34], q[33];
cx q[62], q[61];
cx q[90], q[89];
cx q[21], q[20];
cx q[49], q[48];
cx q[77], q[76];
cx q[10], q[24];
cx q[38], q[52];
cx q[66], q[80];
cx q[2], q[11];
cx q[27], q[39];
cx q[55], q[67];
cx q[14], q[28];
cx q[42], q[56];
cx q[70], q[84];
cx q[5], q[15];
cx q[31], q[43];
cx q[59], q[71];
cx q[18], q[32];
cx q[46], q[60];
cx q[74], q[88];
cx q[8], q[19];
cx q[35], q[47];
cx q[63], q[75];
cx q[22], q[36];
cx q[50], q[64];
cx q[78], q[92];
barrier q;

cx q[26], q[12];
cx q[54], q[40];
cx q[82], q[68];
cx q[13], q[3];
cx q[41], q[29];
cx q[69], q[57];
cx q[94], q[85];
cx q[30], q[16];
cx q[58], q[44];
cx q[86], q[72];
cx q[17], q[6];
cx q[45], q[33];
cx q[73], q[61];
cx q[95], q[89];
cx q[34], q[20];
cx q[62], q[48];
cx q[90], q[76];
cx q[21], q[9];
cx q[49], q[37];
cx q[77], q[65];
cx q[96], q[93];
cx q[10], q[11];
cx q[38], q[39];
cx q[66], q[67];
cx q[27], q[28];
cx q[55], q[56];
cx q[83], q[84];
cx q[14], q[15];
cx q[42], q[43];
cx q[70], q[71];
cx q[31], q[32];
cx q[59], q[60];
cx q[87], q[88];
cx q[18], q[19];
cx q[46], q[47];
cx q[74], q[75];
cx q[35], q[36];
cx q[63], q[64];
cx q[91], q[92];
cx q[22], q[23];
cx q[50], q[51];
cx q[78], q[79];
barrier q;

cx q[26], q[10];
cx q[54], q[38];
cx q[82], q[66];
cx q[13], q[2];
cx q[41], q[27];
cx q[69], q[55];
cx q[94], q[83];
cx q[30], q[14];
cx q[58], q[42];
cx q[86], q[70];
cx q[17], q[5];
cx q[45], q[31];
cx q[73], q[59];
cx q[95], q[87];
cx q[34], q[18];
cx q[62], q[46];
cx q[90], q[74];
cx q[21], q[8];
cx q[49], q[35];
cx q[77], q[63];
cx q[96], q[91];
cx q[0], q[11];
cx q[25], q[39];
cx q[53], q[67];
cx q[12], q[28];
cx q[40], q[56];
cx q[68], q[84];
cx q[3], q[15];
cx q[29], q[43];
cx q[57], q[71];
cx q[16], q[32];
cx q[44], q[60];
cx q[72], q[88];
cx q[6], q[19];
cx q[33], q[47];
cx q[61], q[75];
cx q[20], q[36];
cx q[48], q[64];
cx q[76], q[92];
cx q[9], q[23];
cx q[37], q[51];
cx q[65], q[79];
barrier q;

h q[1];
h q[4];
h q[7];
h q[13];
h q[17];
h q[21];
h q[26];
h q[30];
h q[34];
h q[41];
h q[45];
h q[49];
h q[54];
h q[58];
h q[62];
h q[69];
h q[73];
h q[77];
h q[82];
h q[86];
h q[90];
h q[94];
h q[95];
h q[96];
barrier q;

measure q[1] -> rec[0]; reset q[1]; // decomposed MR
measure q[4] -> rec[1]; reset q[4]; // decomposed MR
measure q[7] -> rec[2]; reset q[7]; // decomposed MR
measure q[11] -> rec[3]; reset q[11]; // decomposed MR
measure q[13] -> rec[4]; reset q[13]; // decomposed MR
measure q[15] -> rec[5]; reset q[15]; // decomposed MR
measure q[17] -> rec[6]; reset q[17]; // decomposed MR
measure q[19] -> rec[7]; reset q[19]; // decomposed MR
measure q[21] -> rec[8]; reset q[21]; // decomposed MR
measure q[23] -> rec[9]; reset q[23]; // decomposed MR
measure q[24] -> rec[10]; reset q[24]; // decomposed MR
measure q[26] -> rec[11]; reset q[26]; // decomposed MR
measure q[28] -> rec[12]; reset q[28]; // decomposed MR
measure q[30] -> rec[13]; reset q[30]; // decomposed MR
measure q[32] -> rec[14]; reset q[32]; // decomposed MR
measure q[34] -> rec[15]; reset q[34]; // decomposed MR
measure q[36] -> rec[16]; reset q[36]; // decomposed MR
measure q[39] -> rec[17]; reset q[39]; // decomposed MR
measure q[41] -> rec[18]; reset q[41]; // decomposed MR
measure q[43] -> rec[19]; reset q[43]; // decomposed MR
measure q[45] -> rec[20]; reset q[45]; // decomposed MR
measure q[47] -> rec[21]; reset q[47]; // decomposed MR
measure q[49] -> rec[22]; reset q[49]; // decomposed MR
measure q[51] -> rec[23]; reset q[51]; // decomposed MR
measure q[52] -> rec[24]; reset q[52]; // decomposed MR
measure q[54] -> rec[25]; reset q[54]; // decomposed MR
measure q[56] -> rec[26]; reset q[56]; // decomposed MR
measure q[58] -> rec[27]; reset q[58]; // decomposed MR
measure q[60] -> rec[28]; reset q[60]; // decomposed MR
measure q[62] -> rec[29]; reset q[62]; // decomposed MR
measure q[64] -> rec[30]; reset q[64]; // decomposed MR
measure q[67] -> rec[31]; reset q[67]; // decomposed MR
measure q[69] -> rec[32]; reset q[69]; // decomposed MR
measure q[71] -> rec[33]; reset q[71]; // decomposed MR
measure q[73] -> rec[34]; reset q[73]; // decomposed MR
measure q[75] -> rec[35]; reset q[75]; // decomposed MR
measure q[77] -> rec[36]; reset q[77]; // decomposed MR
measure q[79] -> rec[37]; reset q[79]; // decomposed MR
measure q[80] -> rec[38]; reset q[80]; // decomposed MR
measure q[82] -> rec[39]; reset q[82]; // decomposed MR
measure q[84] -> rec[40]; reset q[84]; // decomposed MR
measure q[86] -> rec[41]; reset q[86]; // decomposed MR
measure q[88] -> rec[42]; reset q[88]; // decomposed MR
measure q[90] -> rec[43]; reset q[90]; // decomposed MR
measure q[92] -> rec[44]; reset q[92]; // decomposed MR
measure q[94] -> rec[45]; reset q[94]; // decomposed MR
measure q[95] -> rec[46]; reset q[95]; // decomposed MR
measure q[96] -> rec[47]; reset q[96]; // decomposed MR
barrier q;

h q[1];
h q[4];
h q[7];
h q[13];
h q[17];
h q[21];
h q[26];
h q[30];
h q[34];
h q[41];
h q[45];
h q[49];
h q[54];
h q[58];
h q[62];
h q[69];
h q[73];
h q[77];
h q[82];
h q[86];
h q[90];
h q[94];
h q[95];
h q[96];
barrier q;

cx q[1], q[2];
cx q[26], q[27];
cx q[54], q[55];
cx q[82], q[83];
cx q[13], q[14];
cx q[41], q[42];
cx q[69], q[70];
cx q[4], q[5];
cx q[30], q[31];
cx q[58], q[59];
cx q[86], q[87];
cx q[17], q[18];
cx q[45], q[46];
cx q[73], q[74];
cx q[7], q[8];
cx q[34], q[35];
cx q[62], q[63];
cx q[90], q[91];
cx q[21], q[22];
cx q[49], q[50];
cx q[77], q[78];
cx q[25], q[24];
cx q[53], q[52];
cx q[81], q[80];
cx q[12], q[11];
cx q[40], q[39];
cx q[68], q[67];
cx q[29], q[28];
cx q[57], q[56];
cx q[85], q[84];
cx q[16], q[15];
cx q[44], q[43];
cx q[72], q[71];
cx q[33], q[32];
cx q[61], q[60];
cx q[89], q[88];
cx q[20], q[19];
cx q[48], q[47];
cx q[76], q[75];
cx q[37], q[36];
cx q[65], q[64];
cx q[93], q[92];
barrier q;

cx q[1], q[0];
cx q[26], q[25];
cx q[54], q[53];
cx q[82], q[81];
cx q[13], q[12];
cx q[41], q[40];
cx q[69], q[68];
cx q[4], q[3];
cx q[30], q[29];
cx q[58], q[57];
cx q[86], q[85];
cx q[17], q[16];
cx q[45], q[44];
cx q[73], q[72];
cx q[7], q[6];
cx q[34], q[33];
cx q[62], q[61];
cx q[90], q[89];
cx q[21], q[20];
cx q[49], q[48];
cx q[77], q[76];
cx q[10], q[24];
cx q[38], q[52];
cx q[66], q[80];
cx q[2], q[11];
cx q[27], q[39];
cx q[55], q[67];
cx q[14], q[28];
cx q[42], q[56];
cx q[70], q[84];
cx q[5], q[15];
cx q[31], q[43];
cx q[59], q[71];
cx q[18], q[32];
cx q[46], q[60];
cx q[74], q[88];
cx q[8], q[19];
cx q[35], q[47];
cx q[63], q[75];
cx q[22], q[36];
cx q[50], q[64];
cx q[78], q[92];
barrier q;

cx q[26], q[12];
cx q[54], q[40];
cx q[82], q[68];
cx q[13], q[3];
cx q[41], q[29];
cx q[69], q[57];
cx q[94], q[85];
cx q[30], q[16];
cx q[58], q[44];
cx q[86], q[72];
cx q[17], q[6];
cx q[45], q[33];
cx q[73], q[61];
cx q[95], q[89];
cx q[34], q[20];
cx q[62], q[48];
cx q[90], q[76];
cx q[21], q[9];
cx q[49], q[37];
cx q[77], q[65];
cx q[96], q[93];
cx q[10], q[11];
cx q[38], q[39];
cx q[66], q[67];
cx q[27], q[28];
cx q[55], q[56];
cx q[83], q[84];
cx q[14], q[15];
cx q[42], q[43];
cx q[70], q[71];
cx q[31], q[32];
cx q[59], q[60];
cx q[87], q[88];
cx q[18], q[19];
cx q[46], q[47];
cx q[74], q[75];
cx q[35], q[36];
cx q[63], q[64];
cx q[91], q[92];
cx q[22], q[23];
cx q[50], q[51];
cx q[78], q[79];
barrier q;

cx q[26], q[10];
cx q[54], q[38];
cx q[82], q[66];
cx q[13], q[2];
cx q[41], q[27];
cx q[69], q[55];
cx q[94], q[83];
cx q[30], q[14];
cx q[58], q[42];
cx q[86], q[70];
cx q[17], q[5];
cx q[45], q[31];
cx q[73], q[59];
cx q[95], q[87];
cx q[34], q[18];
cx q[62], q[46];
cx q[90], q[74];
cx q[21], q[8];
cx q[49], q[35];
cx q[77], q[63];
cx q[96], q[91];
cx q[0], q[11];
cx q[25], q[39];
cx q[53], q[67];
cx q[12], q[28];
cx q[40], q[56];
cx q[68], q[84];
cx q[3], q[15];
cx q[29], q[43];
cx q[57], q[71];
cx q[16], q[32];
cx q[44], q[60];
cx q[72], q[88];
cx q[6], q[19];
cx q[33], q[47];
cx q[61], q[75];
cx q[20], q[36];
cx q[48], q[64];
cx q[76], q[92];
cx q[9], q[23];
cx q[37], q[51];
cx q[65], q[79];
barrier q;

h q[1];
h q[4];
h q[7];
h q[13];
h q[17];
h q[21];
h q[26];
h q[30];
h q[34];
h q[41];
h q[45];
h q[49];
h q[54];
h q[58];
h q[62];
h q[69];
h q[73];
h q[77];
h q[82];
h q[86];
h q[90];
h q[94];
h q[95];
h q[96];
barrier q;

measure q[1] -> rec[48]; reset q[1]; // decomposed MR
measure q[4] -> rec[49]; reset q[4]; // decomposed MR
measure q[7] -> rec[50]; reset q[7]; // decomposed MR
measure q[11] -> rec[51]; reset q[11]; // decomposed MR
measure q[13] -> rec[52]; reset q[13]; // decomposed MR
measure q[15] -> rec[53]; reset q[15]; // decomposed MR
measure q[17] -> rec[54]; reset q[17]; // decomposed MR
measure q[19] -> rec[55]; reset q[19]; // decomposed MR
measure q[21] -> rec[56]; reset q[21]; // decomposed MR
measure q[23] -> rec[57]; reset q[23]; // decomposed MR
measure q[24] -> rec[58]; reset q[24]; // decomposed MR
measure q[26] -> rec[59]; reset q[26]; // decomposed MR
measure q[28] -> rec[60]; reset q[28]; // decomposed MR
measure q[30] -> rec[61]; reset q[30]; // decomposed MR
measure q[32] -> rec[62]; reset q[32]; // decomposed MR
measure q[34] -> rec[63]; reset q[34]; // decomposed MR
measure q[36] -> rec[64]; reset q[36]; // decomposed MR
measure q[39] -> rec[65]; reset q[39]; // decomposed MR
measure q[41] -> rec[66]; reset q[41]; // decomposed MR
measure q[43] -> rec[67]; reset q[43]; // decomposed MR
measure q[45] -> rec[68]; reset q[45]; // decomposed MR
measure q[47] -> rec[69]; reset q[47]; // decomposed MR
measure q[49] -> rec[70]; reset q[49]; // decomposed MR
measure q[51] -> rec[71]; reset q[51]; // decomposed MR
measure q[52] -> rec[72]; reset q[52]; // decomposed MR
measure q[54] -> rec[73]; reset q[54]; // decomposed MR
measure q[56] -> rec[74]; reset q[56]; // decomposed MR
measure q[58] -> rec[75]; reset q[58]; // decomposed MR
measure q[60] -> rec[76]; reset q[60]; // decomposed MR
measure q[62] -> rec[77]; reset q[62]; // decomposed MR
measure q[64] -> rec[78]; reset q[64]; // decomposed MR
measure q[67] -> rec[79]; reset q[67]; // decomposed MR
measure q[69] -> rec[80]; reset q[69]; // decomposed MR
measure q[71] -> rec[81]; reset q[71]; // decomposed MR
measure q[73] -> rec[82]; reset q[73]; // decomposed MR
measure q[75] -> rec[83]; reset q[75]; // decomposed MR
measure q[77] -> rec[84]; reset q[77]; // decomposed MR
measure q[79] -> rec[85]; reset q[79]; // decomposed MR
measure q[80] -> rec[86]; reset q[80]; // decomposed MR
measure q[82] -> rec[87]; reset q[82]; // decomposed MR
measure q[84] -> rec[88]; reset q[84]; // decomposed MR
measure q[86] -> rec[89]; reset q[86]; // decomposed MR
measure q[88] -> rec[90]; reset q[88]; // decomposed MR
measure q[90] -> rec[91]; reset q[90]; // decomposed MR
measure q[92] -> rec[92]; reset q[92]; // decomposed MR
measure q[94] -> rec[93]; reset q[94]; // decomposed MR
measure q[95] -> rec[94]; reset q[95]; // decomposed MR
measure q[96] -> rec[95]; reset q[96]; // decomposed MR
barrier q;

h q[1];
h q[4];
h q[7];
h q[13];
h q[17];
h q[21];
h q[26];
h q[30];
h q[34];
h q[41];
h q[45];
h q[49];
h q[54];
h q[58];
h q[62];
h q[69];
h q[73];
h q[77];
h q[82];
h q[86];
h q[90];
h q[94];
h q[95];
h q[96];
barrier q;

cx q[1], q[2];
cx q[26], q[27];
cx q[54], q[55];
cx q[82], q[83];
cx q[13], q[14];
cx q[41], q[42];
cx q[69], q[70];
cx q[4], q[5];
cx q[30], q[31];
cx q[58], q[59];
cx q[86], q[87];
cx q[17], q[18];
cx q[45], q[46];
cx q[73], q[74];
cx q[7], q[8];
cx q[34], q[35];
cx q[62], q[63];
cx q[90], q[91];
cx q[21], q[22];
cx q[49], q[50];
cx q[77], q[78];
cx q[25], q[24];
cx q[53], q[52];
cx q[81], q[80];
cx q[12], q[11];
cx q[40], q[39];
cx q[68], q[67];
cx q[29], q[28];
cx q[57], q[56];
cx q[85], q[84];
cx q[16], q[15];
cx q[44], q[43];
cx q[72], q[71];
cx q[33], q[32];
cx q[61], q[60];
cx q[89], q[88];
cx q[20], q[19];
cx q[48], q[47];
cx q[76], q[75];
cx q[37], q[36];
cx q[65], q[64];
cx q[93], q[92];
barrier q;

cx q[1], q[0];
cx q[26], q[25];
cx q[54], q[53];
cx q[82], q[81];
cx q[13], q[12];
cx q[41], q[40];
cx q[69], q[68];
cx q[4], q[3];
cx q[30], q[29];
cx q[58], q[57];
cx q[86], q[85];
cx q[17], q[16];
cx q[45], q[44];
cx q[73], q[72];
cx q[7], q[6];
cx q[34], q[33];
cx q[62], q[61];
cx q[90], q[89];
cx q[21], q[20];
cx q[49], q[48];
cx q[77], q[76];
cx q[10], q[24];
cx q[38], q[52];
cx q[66], q[80];
cx q[2], q[11];
cx q[27], q[39];
cx q[55], q[67];
cx q[14], q[28];
cx q[42], q[56];
cx q[70], q[84];
cx q[5], q[15];
cx q[31], q[43];
cx q[59], q[71];
cx q[18], q[32];
cx q[46], q[60];
cx q[74], q[88];
cx q[8], q[19];
cx q[35], q[47];
cx q[63], q[75];
cx q[22], q[36];
cx q[50], q[64];
cx q[78], q[92];
barrier q;

cx q[26], q[12];
cx q[54], q[40];
cx q[82], q[68];
cx q[13], q[3];
cx q[41], q[29];
cx q[69], q[57];
cx q[94], q[85];
cx q[30], q[16];
cx q[58], q[44];
cx q[86], q[72];
cx q[17], q[6];
cx q[45], q[33];
cx q[73], q[61];
cx q[95], q[89];
cx q[34], q[20];
cx q[62], q[48];
cx q[90], q[76];
cx q[21], q[9];
cx q[49], q[37];
cx q[77], q[65];
cx q[96], q[93];
cx q[10], q[11];
cx q[38], q[39];
cx q[66], q[67];
cx q[27], q[28];
cx q[55], q[56];
cx q[83], q[84];
cx q[14], q[15];
cx q[42], q[43];
cx q[70], q[71];
cx q[31], q[32];
cx q[59], q[60];
cx q[87], q[88];
cx q[18], q[19];
cx q[46], q[47];
cx q[74], q[75];
cx q[35], q[36];
cx q[63], q[64];
cx q[91], q[92];
cx q[22], q[23];
cx q[50], q[51];
cx q[78], q[79];
barrier q;

cx q[26], q[10];
cx q[54], q[38];
cx q[82], q[66];
cx q[13], q[2];
cx q[41], q[27];
cx q[69], q[55];
cx q[94], q[83];
cx q[30], q[14];
cx q[58], q[42];
cx q[86], q[70];
cx q[17], q[5];
cx q[45], q[31];
cx q[73], q[59];
cx q[95], q[87];
cx q[34], q[18];
cx q[62], q[46];
cx q[90], q[74];
cx q[21], q[8];
cx q[49], q[35];
cx q[77], q[63];
cx q[96], q[91];
cx q[0], q[11];
cx q[25], q[39];
cx q[53], q[67];
cx q[12], q[28];
cx q[40], q[56];
cx q[68], q[84];
cx q[3], q[15];
cx q[29], q[43];
cx q[57], q[71];
cx q[16], q[32];
cx q[44], q[60];
cx q[72], q[88];
cx q[6], q[19];
cx q[33], q[47];
cx q[61], q[75];
cx q[20], q[36];
cx q[48], q[64];
cx q[76], q[92];
cx q[9], q[23];
cx q[37], q[51];
cx q[65], q[79];
barrier q;

h q[1];
h q[4];
h q[7];
h q[13];
h q[17];
h q[21];
h q[26];
h q[30];
h q[34];
h q[41];
h q[45];
h q[49];
h q[54];
h q[58];
h q[62];
h q[69];
h q[73];
h q[77];
h q[82];
h q[86];
h q[90];
h q[94];
h q[95];
h q[96];
barrier q;

measure q[1] -> rec[96]; reset q[1]; // decomposed MR
measure q[4] -> rec[97]; reset q[4]; // decomposed MR
measure q[7] -> rec[98]; reset q[7]; // decomposed MR
measure q[11] -> rec[99]; reset q[11]; // decomposed MR
measure q[13] -> rec[100]; reset q[13]; // decomposed MR
measure q[15] -> rec[101]; reset q[15]; // decomposed MR
measure q[17] -> rec[102]; reset q[17]; // decomposed MR
measure q[19] -> rec[103]; reset q[19]; // decomposed MR
measure q[21] -> rec[104]; reset q[21]; // decomposed MR
measure q[23] -> rec[105]; reset q[23]; // decomposed MR
measure q[24] -> rec[106]; reset q[24]; // decomposed MR
measure q[26] -> rec[107]; reset q[26]; // decomposed MR
measure q[28] -> rec[108]; reset q[28]; // decomposed MR
measure q[30] -> rec[109]; reset q[30]; // decomposed MR
measure q[32] -> rec[110]; reset q[32]; // decomposed MR
measure q[34] -> rec[111]; reset q[34]; // decomposed MR
measure q[36] -> rec[112]; reset q[36]; // decomposed MR
measure q[39] -> rec[113]; reset q[39]; // decomposed MR
measure q[41] -> rec[114]; reset q[41]; // decomposed MR
measure q[43] -> rec[115]; reset q[43]; // decomposed MR
measure q[45] -> rec[116]; reset q[45]; // decomposed MR
measure q[47] -> rec[117]; reset q[47]; // decomposed MR
measure q[49] -> rec[118]; reset q[49]; // decomposed MR
measure q[51] -> rec[119]; reset q[51]; // decomposed MR
measure q[52] -> rec[120]; reset q[52]; // decomposed MR
measure q[54] -> rec[121]; reset q[54]; // decomposed MR
measure q[56] -> rec[122]; reset q[56]; // decomposed MR
measure q[58] -> rec[123]; reset q[58]; // decomposed MR
measure q[60] -> rec[124]; reset q[60]; // decomposed MR
measure q[62] -> rec[125]; reset q[62]; // decomposed MR
measure q[64] -> rec[126]; reset q[64]; // decomposed MR
measure q[67] -> rec[127]; reset q[67]; // decomposed MR
measure q[69] -> rec[128]; reset q[69]; // decomposed MR
measure q[71] -> rec[129]; reset q[71]; // decomposed MR
measure q[73] -> rec[130]; reset q[73]; // decomposed MR
measure q[75] -> rec[131]; reset q[75]; // decomposed MR
measure q[77] -> rec[132]; reset q[77]; // decomposed MR
measure q[79] -> rec[133]; reset q[79]; // decomposed MR
measure q[80] -> rec[134]; reset q[80]; // decomposed MR
measure q[82] -> rec[135]; reset q[82]; // decomposed MR
measure q[84] -> rec[136]; reset q[84]; // decomposed MR
measure q[86] -> rec[137]; reset q[86]; // decomposed MR
measure q[88] -> rec[138]; reset q[88]; // decomposed MR
measure q[90] -> rec[139]; reset q[90]; // decomposed MR
measure q[92] -> rec[140]; reset q[92]; // decomposed MR
measure q[94] -> rec[141]; reset q[94]; // decomposed MR
measure q[95] -> rec[142]; reset q[95]; // decomposed MR
measure q[96] -> rec[143]; reset q[96]; // decomposed MR
measure q[0] -> rec[144];
measure q[2] -> rec[145];
measure q[3] -> rec[146];
measure q[5] -> rec[147];
measure q[6] -> rec[148];
measure q[8] -> rec[149];
measure q[9] -> rec[150];
measure q[10] -> rec[151];
measure q[12] -> rec[152];
measure q[14] -> rec[153];
measure q[16] -> rec[154];
measure q[18] -> rec[155];
measure q[20] -> rec[156];
measure q[22] -> rec[157];
measure q[25] -> rec[158];
measure q[27] -> rec[159];
measure q[29] -> rec[160];
measure q[31] -> rec[161];
measure q[33] -> rec[162];
measure q[35] -> rec[163];
measure q[37] -> rec[164];
measure q[38] -> rec[165];
measure q[40] -> rec[166];
measure q[42] -> rec[167];
measure q[44] -> rec[168];
measure q[46] -> rec[169];
measure q[48] -> rec[170];
measure q[50] -> rec[171];
measure q[53] -> rec[172];
measure q[55] -> rec[173];
measure q[57] -> rec[174];
measure q[59] -> rec[175];
measure q[61] -> rec[176];
measure q[63] -> rec[177];
measure q[65] -> rec[178];
measure q[66] -> rec[179];
measure q[68] -> rec[180];
measure q[70] -> rec[181];
measure q[72] -> rec[182];
measure q[74] -> rec[183];
measure q[76] -> rec[184];
measure q[78] -> rec[185];
measure q[81] -> rec[186];
measure q[83] -> rec[187];
measure q[85] -> rec[188];
measure q[87] -> rec[189];
measure q[89] -> rec[190];
measure q[91] -> rec[191];
measure q[93] -> rec[192];

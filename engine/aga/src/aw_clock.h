/* SPDX-License-Identifier: GPL-2.0-or-later */
#ifndef AW_CLOCK_H
#define AW_CLOCK_H
int AW_ClockEnsure(void);
int AW_ClockAdvance(int milliseconds);
int AW_ClockSetHour(double hour);
int AW_ClockSetTime(int hour,int minute);
void AW_ClockDate(int *year,int *month,int *day,int *hour,int *minute);
int AW_ClockReady(void);  /* 1 when the clock has started; a read, it starts nothing (AW_ClockEnsure does) */
int AW_ClockDays(void);   /* days since the start, 0 = 16 Last Seed 3E 427 */
int AW_ClockSetDays(int days);   /* the days since the start set, the time of day kept; 0 out of range */
#endif

#include <stdint.h>
#include <stddef.h>

/* Full CFA tile-layout: [R,Gr;Gb,B] -> [B,Gb;Gr,R], all samples exact. */
int raw_cfa_full_tile(uint8_t *p, size_t size, unsigned width, unsigned height, size_t stride) {
    if (!p || !width || !height || width > 16384 || height > 16384 || width % 4 || height % 2) return 0;
    size_t packed = (size_t)(width / 4) * 5;
    if (stride < packed || stride > size || height > size / stride) return 0;
    for (unsigned y = 0; y < height; y += 2) {
        uint8_t *a = p + (size_t)y * stride, *b = a + stride;
        for (size_t g = 0; g < packed; g += 5) {
            uint8_t a0=a[g],a1=a[g+1],a2=a[g+2],a3=a[g+3],at=a[g+4],bt=b[g+4];
            a[g]=b[g+1];a[g+1]=b[g];a[g+2]=b[g+3];a[g+3]=b[g+2];
            b[g]=a1;b[g+1]=a0;b[g+2]=a3;b[g+3]=a2;
            a[g+4]=(uint8_t)(((bt&0x33)<<2)|((bt&0xcc)>>2));
            b[g+4]=(uint8_t)(((at&0x33)<<2)|((at&0xcc)>>2));
        }
    }
    return 1;
}

#ifdef TEST_RAW_CFA
#include <assert.h>
#include <string.h>
#include <stdio.h>
static unsigned get(const uint8_t *p, unsigned x) { size_t g=(x/4)*5; unsigned i=x%4; return ((unsigned)p[g+i]<<2)|((p[g+4]>>(2*i))&3); }
static void put(uint8_t *p, unsigned x, unsigned v) {size_t g=(x/4)*5; unsigned i=x%4;p[g+i]=(uint8_t)(v>>2);p[g+4]=(uint8_t)((p[g+4]&~(3u<<(2*i)))|((v&3)<<(2*i)));}
int main(void) {
    uint8_t frame[4*12], before[sizeof frame]; memset(frame,0xa5,sizeof frame);
    for(unsigned y=0;y<4;y++)for(unsigned x=0;x<8;x++)put(frame+y*12,x,(y*173+x*97+3)%1024);
    memcpy(before,frame,sizeof frame); assert(raw_cfa_full_tile(frame,sizeof frame,8,4,12));
    for(unsigned y=0;y<4;y++)for(unsigned x=0;x<8;x++) {
        unsigned sx=x^1,sy=y^1;
        assert(get(frame+y*12,x)==get(before+sy*12,sx));
    }
    for(unsigned y=0;y<4;y++)assert(!memcmp(frame+y*12+10,before+y*12+10,2));
    assert(raw_cfa_full_tile(frame,sizeof frame,8,4,12)); assert(!memcmp(before,frame,sizeof frame));
    assert(!raw_cfa_full_tile(frame,sizeof frame,6,4,12));assert(!raw_cfa_full_tile(frame,sizeof frame,8,3,12));
    assert(!raw_cfa_full_tile(frame,sizeof frame,8,4,9));assert(!raw_cfa_full_tile(frame,47,8,4,12));assert(!memcmp(before,frame,sizeof frame));
    for(unsigned low=0;low<256;low++){ uint8_t v[10]={0,0,0,0,(uint8_t)low,0,0,0,0,(uint8_t)(255-low)},q[10];memcpy(q,v,10);assert(raw_cfa_full_tile(v,10,4,2,5));for(unsigned y=0;y<2;y++)for(unsigned x=0;x<4;x++){unsigned sx=x^1,sy=y^1;assert(get(v+y*5,x)==get(q+sy*5,sx));}}
    puts("PASS: full CFA tile-layout MIPI10, all channel samples/low bits/padding preserved, invalid bounds refused, involution verified");
}
#endif

import AppKit
let rep=NSBitmapImageRep(bitmapDataPlanes:nil,pixelsWide:1024,pixelsHigh:1024,bitsPerSample:8,samplesPerPixel:4,hasAlpha:true,isPlanar:false,colorSpaceName:.deviceRGB,bytesPerRow:0,bitsPerPixel:0)!
NSGraphicsContext.saveGraphicsState();NSGraphicsContext.current=NSGraphicsContext(bitmapImageRep:rep)!
let ctx=NSGraphicsContext.current!.cgContext
func c(_ r:CGFloat,_ g:CGFloat,_ b:CGFloat,_ a:CGFloat=1)->NSColor{NSColor(srgbRed:r,green:g,blue:b,alpha:a)}
let yaw=CGFloat.pi/4,pitch=CGFloat.pi*27/180
let h=cos(yaw),v=sin(yaw)*sin(pitch),zv=cos(pitch)
func P(_ x:CGFloat,_ y:CGFloat,_ z:CGFloat)->CGPoint{
 CGPoint(x:265+h*(x+y),y:350+v*(-x+y)+zv*z)
}
func poly(_ pts:[CGPoint],_ fill:NSColor,_ stroke:NSColor?=nil,_ w:CGFloat=6){
 ctx.beginPath();ctx.addLines(between:pts);ctx.closePath();ctx.setFillColor(fill.cgColor)
 if let stroke=stroke{ctx.setStrokeColor(stroke.cgColor);ctx.setLineJoin(.round);ctx.setLineWidth(w);ctx.drawPath(using:.fillStroke)}else{ctx.fillPath()}
}
func line(_ pts:[CGPoint],_ stroke:NSColor,_ width:CGFloat){
 ctx.beginPath();ctx.addLines(between:pts);ctx.setStrokeColor(stroke.cgColor);ctx.setLineCap(.round);ctx.setLineJoin(.round);ctx.setLineWidth(width);ctx.strokePath()
}
func plate(_ x1:CGFloat,_ x2:CGFloat,_ y1:CGFloat,_ y2:CGFloat,_ z:CGFloat,_ fill:NSColor,_ stroke:NSColor?=nil){poly([P(x1,y1,z),P(x2,y1,z),P(x2,y2,z),P(x1,y2,z)],fill,stroke)}
func front(_ x1:CGFloat,_ x2:CGFloat,_ y:CGFloat,_ z1:CGFloat,_ z2:CGFloat,_ fill:NSColor,_ stroke:NSColor?=nil){poly([P(x1,y,z1),P(x2,y,z1),P(x2,y,z2),P(x1,y,z2)],fill,stroke)}
func side(_ x:CGFloat,_ y1:CGFloat,_ y2:CGFloat,_ z1:CGFloat,_ z2:CGFloat,_ fill:NSColor,_ stroke:NSColor?=nil){poly([P(x,y1,z1),P(x,y2,z1),P(x,y2,z2),P(x,y1,z2)],fill,stroke)}
func floorCircle(_ x:CGFloat,_ y:CGFloat,_ z:CGFloat,_ r:CGFloat,_ fill:NSColor){let pts=(0...72).map{i in let t=CGFloat(i)*CGFloat.pi/36;return P(x+r*cos(t),y+r*sin(t),z)};poly(pts,fill)}
func frontCircle(_ x:CGFloat,_ y:CGFloat,_ z:CGFloat,_ r:CGFloat,_ fill:NSColor){let pts=(0...48).map{i in let t=CGFloat(i)*CGFloat.pi/24;return P(x+r*cos(t),y,z+r*sin(t))};poly(pts,fill)}
let bg=NSBezierPath(roundedRect:NSRect(x:64,y:64,width:896,height:896),xRadius:214,yRadius:214)
NSGradient(starting:c(1,0.99,0.87),ending:c(1,0.76,0.55))!.draw(in:bg,angle:55)
let edge=c(0.57,0.27,0.13),gold=c(1,0.80,0.31),orange=c(0.98,0.60,0.19),cream=c(1,0.95,0.72),coral=c(0.98,0.33,0.22),deep=c(0.76,0.40,0.18),shadow=c(0.64,0.34,0.16,0.18)
// Rectangular upright cabinet: one projection, common horizontal and vertical axes.
let w:CGFloat=470,depth:CGFloat=285,extensionDepth:CGFloat=190
plate(-7,w+10,-5,depth+12,-16,shadow)
front(0,w,0,0,178,gold,edge)
side(w,0,depth,0,178,orange,edge)
front(16,w-16,-3,17,161,c(1,0.87,0.47),deep)
line([P(160,-6,44),P(310,-6,44)],edge,20)
line([P(175,-7,48),P(295,-7,48)],cream,7)
// Fixed casing with a dark upper opening; the cover never hinges or disappears.
side(w,0,depth,178,350,orange,edge)
front(0,w,0,178,350,c(0.69,0.35,0.17),edge)
front(0,w,0,327,350,gold,edge)
plate(0,w,0,depth,350,c(1,0.85,0.39),edge)
// Small gauge lies FLAT on the firm top cover and shares its exact projection.
let gx:CGFloat=235,gy:CGFloat=154,gz:CGFloat=351,gr:CGFloat=96
let track=(0...40).map{i in let angle=CGFloat.pi - CGFloat(i)*CGFloat.pi/40;return P(gx+gr*cos(angle),gy+gr*sin(angle),gz)}
line(track,c(0.78,0.47,0.24),28)
line(Array(track.prefix(24)),coral,28)
line([P(gx,gy,gz+1),P(gx+39,gy+71,gz+1)],edge,16)
floorCircle(gx,gy,gz+2,16,edge)
// The upper drawer moves linearly along -Y by exactly 2/3 of cabinet depth.
let y0 = -extensionDepth,y1:CGFloat=0,z0:CGFloat=180,z1:CGFloat=326
front(0,w,y0,z0,z1,gold,edge)
side(w,y0,y1,z0,z1,orange,edge)
plate(0,w,y0,y1,z1,gold,edge)
plate(17,w-17,y0+14,y1-9,z1-9,deep)
plate(26,w-26,y0+19,y1-17,z1-34,c(0.90,0.56,0.30))
// HDD in the revealed region; its lower edge disappears behind the full-height front rim.
let hz:CGFloat=315
plate(68,w-68,y0+23,y1-12,hz,cream,edge)
floorCircle(209,-101,hz+1,72,deep)
floorCircle(209,-101,hz+2,61,c(1,0.82,0.39))
floorCircle(209,-101,hz+3,45,cream)
floorCircle(209,-101,hz+4,15,edge)
floorCircle(209,-101,hz+5,7,cream)
floorCircle(360,-145,hz+4,18,edge)
line([P(360,-145,hz+5),P(323,-93,hz+5),P(246,-94,hz+5)],edge,13)
floorCircle(246,-94,hz+6,9,coral)
// Front/near side at the same height, occluding part of the HDD naturally.
side(w,y0,y1,z0,z1,orange,edge)
front(0,w,y0,z0,z1,gold,edge)
line([P(6,y0-1,z1-2),P(w-6,y0-1,z1-2)],cream,9)
line([P(160,y0-4,251),P(310,y0-4,251)],edge,20)
line([P(175,y0-5,255),P(295,y0-5,255)],cream,7)
NSGraphicsContext.restoreGraphicsState()
try! rep.representation(using:.png,properties:[:])!.write(to:URL(fileURLWithPath:CommandLine.arguments[1]))

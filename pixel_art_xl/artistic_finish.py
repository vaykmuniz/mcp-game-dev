"""Adaptive color ramps followed by spatially aware pixel clustering."""
from collections import Counter, deque

import numpy as np
from PIL import Image

PROFILES = {
    "strict": {"families": 3, "tone_count": 3, "budget": 8, "merge_delta": .055},
    "classic": {"families": 4, "tone_count": 3, "budget": 12, "merge_delta": .045},
    "detailed": {"families": 4, "tone_count": 4, "budget": 16, "merge_delta": .035},
}
PALETTE_BUDGETS = (6, 8, 12, 16, 24, 32)


def _srgb_to_oklab(rgb):
    rgb = np.asarray(rgb, dtype=np.float64) / 255.0
    linear = np.where(rgb <= .04045, rgb / 12.92, ((rgb + .055) / 1.055) ** 2.4)
    lms = linear @ np.array([[.4122214708, .2119034982, .0883024619],
                             [.5363325363, .6806995451, .2817188376],
                             [.0514459929, .1073969566, .6299787005]])
    lms = np.cbrt(lms)
    return lms @ np.array([[.2104542553, 1.9779984951, .0259040371],
                           [.7936177850, -2.4285922050, .7827717662],
                           [-.0040720468, .4505937099, -.8086757660]])


def _oklab_to_srgb(lab):
    l, a, b = np.asarray(lab, dtype=np.float64)
    l_ = l + .3963377774*a + .2158037573*b
    m_ = l - .1055613458*a - .0638541728*b
    s_ = l - .0894841775*a - 1.2914855480*b
    linear = np.array([[4.0767416621, -3.3077115913, .2309699292],
                       [-1.2684380046, 2.6097574011, -.3413193965],
                       [-.0041960863, -.7034186147, 1.7076147010]]) @ np.array([l_**3, m_**3, s_**3])
    srgb = np.where(linear <= .0031308, linear*12.92,
                    1.055*np.maximum(linear, 0)**(1/2.4)-.055)
    return np.clip(np.rint(srgb*255), 0, 255).astype(np.uint8)


def _gamut_rgb(lab):
    """Preserve hue/lightness while reducing chroma into the sRGB gamut."""
    value=np.asarray(lab,dtype=np.float64).copy()
    chroma=np.linalg.norm(value[1:])
    def raw_srgb(v):
        l,a,b=v
        lp=l+.3963377774*a+.2158037573*b
        mp=l-.1055613458*a-.0638541728*b
        sp=l-.0894841775*a-1.291485548*b
        linear=np.array([[4.0767416621,-3.3077115913,.2309699292],[-1.2684380046,2.6097574011,-.3413193965],[-.0041960863,-.7034186147,1.7076147010]])@np.array([lp**3,mp**3,sp**3])
        return np.where(linear<=.0031308,linear*12.92,1.055*np.maximum(linear,0)**(1/2.4)-.055)
    if np.all((raw_srgb(value)>=0)&(raw_srgb(value)<=1)):
        return np.clip(np.rint(raw_srgb(value)*255),0,255).astype(np.uint8)
    original=value[1:].copy()
    for factor in np.linspace(.95,0,20):
        value[1:]=original*factor
        raw=raw_srgb(value)
        if np.all((raw>=0)&(raw<=1)) or factor==0:
            return np.clip(np.rint(raw*255),0,255).astype(np.uint8)
    return np.clip(_oklab_to_srgb(np.array([value[0],0,0])),1,254)


def _connected(mask):
    """Yield 4-connected components as lists of (y,x) pixels."""
    seen = np.zeros(mask.shape, dtype=bool)
    h, w = mask.shape
    for y, x in zip(*np.nonzero(mask)):
        if seen[y, x]:
            continue
        seen[y, x] = True
        queue = [(int(y), int(x))]
        component = []
        while queue:
            cy, cx = queue.pop()
            component.append((cy, cx))
            for ny, nx in ((cy-1,cx),(cy+1,cx),(cy,cx-1),(cy,cx+1)):
                if 0 <= ny < h and 0 <= nx < w and mask[ny,nx] and not seen[ny,nx]:
                    seen[ny,nx] = True
                    queue.append((ny,nx))
        yield component


def _background_mask(rgba):
    """Identify uniform border-connected matte, allowing small edge noise."""
    h, w = rgba.shape[:2]
    border = np.concatenate((rgba[0,:,:3], rgba[-1,:,:3], rgba[:,0,:3], rgba[:,-1,:3]))
    matte = np.median(border, axis=0)
    lab = _srgb_to_oklab(np.vstack((rgba[:,:,:3].reshape(-1,3), matte[None,:])))
    pixels, target = lab[:-1].reshape(h,w,3), lab[-1]
    candidate = np.linalg.norm(pixels-target, axis=2) <= .035
    outside = np.zeros((h,w), bool)
    queue = deque()
    for y,x in zip(*np.nonzero(candidate & ((np.indices((h,w))[0]==0) | (np.indices((h,w))[0]==h-1) |
                                               (np.indices((h,w))[1]==0) | (np.indices((h,w))[1]==w-1)))):
        if rgba[y,x,3] >= 128 and not outside[y,x]:
            outside[y,x] = True
            queue.append((int(y),int(x)))
    while queue:
        y,x = queue.popleft()
        for ny,nx in ((y-1,x),(y+1,x),(y,x-1),(y,x+1)):
            if 0<=ny<h and 0<=nx<w and candidate[ny,nx] and rgba[ny,nx,3]>=128 and not outside[ny,nx]:
                outside[ny,nx] = True
                queue.append((ny,nx))
    # Avoid erasing a flat-color sprite: matte must cover a substantial edge perimeter.
    perimeter = np.concatenate((outside[0], outside[-1], outside[:,0], outside[:,-1]))
    return outside if perimeter.mean() >= .12 else np.zeros((h,w), bool)


def _weighted_kmeans(lab, weights, k):
    if len(lab) <= k:
        return np.arange(len(lab), dtype=np.int32), lab.copy()
    centers = [lab[int(np.argmax(weights))]]
    while len(centers) < k:
        distances = ((lab[:,None]-np.asarray(centers)[None])**2).sum(2).min(1)
        centers.append(lab[int(np.argmax(distances*weights))])
    centers = np.asarray(centers, float)
    for _ in range(24):
        labels = ((lab[:,None]-centers[None])**2).sum(2).argmin(1)
        for i in range(k):
            selected = labels == i
            if selected.any(): centers[i] = np.average(lab[selected], axis=0, weights=weights[selected])
    return ((lab[:,None]-centers[None])**2).sum(2).argmin(1), centers


def _build_ramps(rgba, budget, profile):
    spec = PROFILES[profile]
    opaque = rgba[...,3] >= 128
    colors, counts = np.unique(rgba[opaque,:3], axis=0, return_counts=True)
    if not len(colors): raise ValueError("Sprite has no opaque pixels after background removal.")
    labs = _srgb_to_oklab(colors)
    chroma = np.linalg.norm(labs[:,1:], axis=1)
    chromatic = chroma >= .025
    labels = np.full(len(colors), -1, dtype=int)
    family_centers = []
    if chromatic.any():
        # Split by perceptual hue angle first, then refine by OKLab k-means.
        # This prevents a single high-frequency cool hue from swallowing warm ramps.
        chroma_lab=labs[chromatic]
        hue=np.arctan2(chroma_lab[:,2],chroma_lab[:,1])
        order=np.argsort(hue)
        sorted_weights=counts[chromatic][order]
        cumulative=np.cumsum(sorted_weights)
        neutral_count=int((~chromatic).any())
        chromatic_slots=max(1,(budget-neutral_count*spec["tone_count"])//spec["tone_count"])
        k=min(spec["families"],chromatic_slots,int(chromatic.sum()))
        seeds=[]
        for quantile in np.linspace(0,1,k,endpoint=False):
            at=min(np.searchsorted(cumulative,cumulative[-1]*quantile),len(order)-1)
            seeds.append(chroma_lab[order[at]])
        family_centers=np.asarray(seeds)
        for _ in range(24):
            chromatic_labels=((chroma_lab[:,None]-family_centers[None])**2).sum(2).argmin(1)
            for family in range(k):
                selected=chromatic_labels==family
                if selected.any(): family_centers[family]=np.average(chroma_lab[selected],axis=0,weights=counts[chromatic][selected])
        labels[chromatic] = chromatic_labels
    family_ids = list(range(len(family_centers)))
    if (~chromatic).any(): family_ids.append(-1)
    palette_lab, family_tones, color_to_index = [], {}, np.zeros(len(colors), int)
    for family in family_ids:
        members = (labels == family) if family >= 0 else (labels == -1)
        indexes = np.flatnonzero(members)
        if not len(indexes): continue
        order = indexes[np.argsort(labs[indexes,0])]
        cumulative = np.cumsum(counts[order]); total = cumulative[-1]
        available=max(1,budget-len(palette_lab))
        tone_count=min(spec["tone_count"],available)
        q = ([.12,.5,.9] if tone_count == 3 else [.08,.38,.68,.94] if tone_count==4 else [.5])
        tones = [labs[order[min(np.searchsorted(cumulative,total*v),len(order)-1)]].copy() for v in q]
        # Enforce monotonic lightness and perceptual separation, retaining hue/sat.
        tones=sorted(tones,key=lambda tone:tone[0])
        base_l=float(np.clip(np.median([tone[0] for tone in tones]),.20,.80))
        step={"strict":.16,"classic":.14,"detailed":.15}[profile]
        levels=np.linspace(-step,step,len(tones))
        for i,tone in enumerate(tones): tone[0]=np.clip(base_l+levels[i],.08,.94)
        # Small hue shifts only; chromatic direction follows the family's own hue.
        if family >= 0:
            for i, angle in enumerate(np.linspace(-.018,.018,len(tones))):
                l,a,b=tones[i]; c,s=np.cos(angle),np.sin(angle)
                tones[i]=np.array([l,c*a-s*b,s*a+c*b])
        perceptual_floor=.10 if profile=="strict" else .085 if profile=="classic" else .075
        for i in range(1,len(tones)):
            distance=np.linalg.norm(tones[i]-tones[i-1])
            if distance<perceptual_floor:
                tones[i][0]=min(.98,tones[i-1][0]+np.sqrt(max(0,perceptual_floor**2-(tones[i][1]-tones[i-1][1])**2-(tones[i][2]-tones[i-1][2])**2)))
            # Account for 8-bit sRGB rounding; move lightness until emitted RGB
            # tones still meet a meaningful OKLab separation.
            for _ in range(16):
                rgb_pair=np.stack((_gamut_rgb(tones[i-1]),_gamut_rgb(tones[i])))
                emitted=_srgb_to_oklab(rgb_pair)
                if np.linalg.norm(emitted[1]-emitted[0])>=.08: break
                tones[i][0]=min(.985,tones[i][0]+.025)
        start = len(palette_lab)
        palette_lab.extend(tones)
        family_tones[int(family)] = list(range(start,start+len(tones)))
        local = np.asarray(tones)
        assignments = ((labs[indexes,None]-local[None])**2).sum(2).argmin(1)
        color_to_index[indexes] = start + assignments
    # Family count is bounded so every ramp fits. Keep ramp tones intact rather
    # than merging perceptually distinct shadow/base/light entries afterward.
    palette_lab = np.asarray(palette_lab)
    if len(palette_lab)>budget:
        raise ValueError("Ramp allocation exceeds profile palette budget.")
    palette_rgb=np.stack([_gamut_rgb(c) for c in palette_lab])
    palette_lab=_srgb_to_oklab(palette_rgb)
    # Reassignment remains within detected family to avoid cross-family hue contamination.
    color_to_index=np.zeros(len(colors),int)
    for family in family_ids:
        members=(labels==family) if family>=0 else (labels==-1)
        indexes=np.flatnonzero(members)
        if not len(indexes): continue
        possible=[idx for idx in family_tones[int(family)] if idx < len(palette_rgb)]
        if not possible: possible=list(range(len(palette_rgb)))
        possible=np.asarray(possible,dtype=int)
        color_to_index[indexes]=possible[((labs[indexes,None]-_srgb_to_oklab(palette_rgb[possible])[None])**2).sum(2).argmin(1)]
    return colors, color_to_index, palette_rgb, labels, family_tones, palette_lab


def _spatial_cluster(data, mask, profile):
    """Replace interior perceptual outliers by local dominant colors.

    Boundary pixels and connected components of size <=2 are protected as likely
    silhouette accents and intentional highlights.
    """
    h,w=mask.shape
    boundary=np.zeros(mask.shape,bool)
    for dy,dx in ((-1,0),(1,0),(0,-1),(0,1)):
        shifted=np.zeros(mask.shape,bool)
        y0=max(0,dy); y1=min(h,h+dy); x0=max(0,dx); x1=min(w,w+dx)
        shifted[y0:y1,x0:x1]=mask[y0-dy:y1-dy,x0-dx:x1-dx]
        boundary |= mask & ~shifted
    lab=_srgb_to_oklab(data[...,:3].reshape(-1,3)).reshape(h,w,3)
    delta={"strict":.11,"classic":.09,"detailed":.07}[profile]
    result=data.copy(); counts=[]
    # Treat same-color connected clusters; consolidate tiny interior clusters only
    # when a neighboring color is perceptually close. Preserve singleton highlights.
    for color in np.unique(data[mask,:3],axis=0):
        same=mask & np.all(data[...,:3]==color,axis=2)
        for component in _connected(same):
            counts.append(len(component))
            if len(component)>2: continue
            candidates=[]
            neighbor_colors=[]
            for y,x in component:
                if boundary[y,x]: continue
                for ny,nx in ((y-1,x),(y+1,x),(y,x-1),(y,x+1),
                              (y-1,x-1),(y-1,x+1),(y+1,x-1),(y+1,x+1)):
                    if 0<=ny<h and 0<=nx<w and mask[ny,nx] and not np.all(data[ny,nx,:3]==color):
                        dist=np.linalg.norm(lab[y,x]-lab[ny,nx])
                        if dist<=delta:
                            candidates.append((dist,ny,nx))
                            neighbor_colors.append(tuple(data[ny,nx,:3]))
            if candidates:
                frequencies=Counter(neighbor_colors)
                winner,count=frequencies.most_common(1)[0]
                if count < max(3,int(np.ceil(len(neighbor_colors)*.6))): continue
                winning_candidates=[item for item in candidates if tuple(data[item[1],item[2],:3])==winner]
                _,ny,nx=min(winning_candidates)
                for y,x in component:
                    if not boundary[y,x]: result[y,x,:3]=data[ny,nx,:3]
    return result, counts


def _clean_interior_singletons(image):
    """Backward-compatible cleanup helper; only changes fully enclosed pixels."""
    data=np.asarray(image.convert("RGBA")).copy(); mask=data[...,3]>=128
    for y,x in zip(*np.nonzero(mask)):
        if y==0 or x==0 or y==63 or x==63: continue
        if not np.all(mask[y-1:y+2,x-1:x+2]): continue
        around=np.concatenate((data[y-1:y+2,x-1:x+2,:3].reshape(-1,3)[:4],
                               data[y-1:y+2,x-1:x+2,:3].reshape(-1,3)[5:]))
        colors,counts=np.unique(around,axis=0,return_counts=True)
        if counts.max()>=5 and not np.any(np.all(around==data[y,x,:3],axis=1)):
            data[y,x,:3]=colors[counts.argmax()]
    return Image.fromarray(data)


def finish_sprite(image: Image.Image, width=64, height=64, palette_colors=None,
                  outline_thickness=2, remove_isolated=True, profile="classic",
                  alpha_mask=None, return_metrics=False):
    if profile not in PROFILES: raise ValueError(f"profile must be one of {tuple(PROFILES)}")
    if palette_colors is not None and palette_colors not in PALETTE_BUDGETS: raise ValueError(f"palette_colors must be one of {PALETTE_BUDGETS}")
    effective_budget=PROFILES[profile]["budget"] if palette_colors is None else palette_colors
    if (width,height)!=(64,64): raise ValueError("Adaptive Color Ramps require 64x64 output.")
    rgba=np.asarray(image.convert("RGBA").resize((width,height),Image.Resampling.NEAREST)).copy()
    if alpha_mask is not None:
        am=np.asarray(alpha_mask.convert("L").resize((width,height),Image.Resampling.NEAREST))>=128
        rgba[...,3]=np.where(am,255,0)
    original_alpha=rgba[...,3].copy()
    if np.all(original_alpha==255) and (width,height)==(64,64): rgba[...,3]=np.where(_background_mask(rgba),0,255)
    mask=rgba[...,3]>=128
    rgba[~mask]=0
    # Ramp extraction occurs only after background removal and uses opaque pixels.
    colors,color_map,palette,labels,families,ramp_lab=_build_ramps(rgba,effective_budget,profile)
    unique,inverse=np.unique(rgba[mask,:3],axis=0,return_inverse=True)
    source_indices=((_srgb_to_oklab(unique)[:,None]-_srgb_to_oklab(colors)[None])**2).sum(2).argmin(1)
    mapped=palette[color_map[source_indices[inverse]]]
    out=np.zeros((height,width,4),np.uint8); out[mask,:3]=mapped; out[mask,3]=255
    out,cluster_sizes=_spatial_cluster(out,mask,profile)
    result=Image.fromarray(out)
    if return_metrics:
        details=analyze_result(result,labels,families,ramp_lab)
        return result,details
    return result


def analyze_result(image, family_labels=None, family_tones=None, ramp_lab=None):
    data=np.asarray(image.convert("RGBA")); mask=data[...,3]>=128
    rgb=data[...,:3]; lab=_srgb_to_oklab(rgb.reshape(-1,3)).reshape(data.shape[0],data.shape[1],3)
    color_components=[]; cluster_sizes=[]
    for color in np.unique(rgb[mask],axis=0):
        components=list(_connected(mask & np.all(rgb==color,axis=2)))
        color_components.extend(components); cluster_sizes.extend(map(len,components))
    isolated=sum(size==1 for size in cluster_sizes)
    palette=np.unique(rgb[mask],axis=0)
    # Output families inferred from palette chroma and hue; report nearest ramp tones.
    plab=_srgb_to_oklab(palette)
    chromatic=np.linalg.norm(plab[:,1:],axis=1)>=.025
    fam_count=max(1,min(4,int(np.ceil(np.sqrt(max(1,chromatic.sum())/3)))))
    labels,centers=_weighted_kmeans(plab[chromatic],np.ones(chromatic.sum()),fam_count) if chromatic.any() else (np.array([],int),np.zeros((0,3)))
    tones_per=[]; distances=[]
    if chromatic.any():
        for family in range(len(centers)):
            group=plab[chromatic][labels==family]
            order=group[np.argsort(group[:,0])]
            # This descriptive palette clustering is not used as a ramp claim.
            tones_per.append(len(order))
            distances.extend(np.linalg.norm(np.diff(order,axis=0),axis=1).tolist())
    planned_tones={str(k):len(v) for k,v in (family_tones or {}).items()}
    planned_distances=[]
    ramp_rgb={str(family):[_gamut_rgb(np.asarray(ramp_lab)[i]) for i in indexes]
              for family,indexes in (family_tones or {}).items()} if ramp_lab is not None else {}
    if ramp_rgb:
        for colors in ramp_rgb.values():
            emitted=np.asarray(colors,dtype=np.uint8)
            emitted_lab=_srgb_to_oklab(emitted)
            order=np.argsort(emitted_lab[:,0]); emitted_lab=emitted_lab[order]
            planned_distances.extend(np.linalg.norm(np.diff(emitted_lab,axis=0),axis=1).tolist())
    return {"family_count":len(family_tones or {}),
            "tones_per_family":list(planned_tones.values()),
            "ramp_tones_by_family":planned_tones,
            "ramp_tone_distances_oklab":planned_distances,
            "ramp_colors_rgb":{family:["#%02x%02x%02x"%tuple(color) for color in colors] for family,colors in ramp_rgb.items()},
            "minimum_ramp_tone_distance_oklab":float(min(planned_distances)) if planned_distances else None,
            "isolated_pixels":int(isolated),
            "cluster_count":len(cluster_sizes),
            "mean_cluster_size":float(np.mean(cluster_sizes)) if cluster_sizes else 0,
            "perceptual_tone_distances_oklab":distances,
            "minimum_tone_distance_oklab":float(min(planned_distances)) if planned_distances else None,
            "palette_colors":int(len(palette)),
            "opaque_pixels":int(mask.sum()),
            "alpha_values":[int(v) for v in np.unique(data[...,3])]}


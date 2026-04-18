import type { AvatarAppearance } from "../types/shop";

const SVG_ASSETS = import.meta.glob("../assets/scratch-shop/*.svg", { eager: true, import: "default" }) as Record<
  string,
  string
>;

const ASSET_BY_KEY: Record<string, string> = Object.fromEntries(
  Object.entries(SVG_ASSETS).map(([path, src]) => {
    const fileName = path.split("/").pop() ?? "";
    const key = fileName.replace(".svg", "");
    return [key, src];
  }),
);

type Props = {
  appearance: AvatarAppearance | null;
};

function layerSrc(assetKey: string | null | undefined): string | null {
  if (!assetKey) {
    return null;
  }

  if (ASSET_BY_KEY[assetKey]) {
    return ASSET_BY_KEY[assetKey];
  }

  if (assetKey.startsWith("background_")) {
    return ASSET_BY_KEY.background_sunny_class ?? null;
  }
  if (assetKey.startsWith("home_decor_")) {
    return ASSET_BY_KEY.home_decor_1 ?? null;
  }
  if (assetKey.startsWith("body_")) {
    return ASSET_BY_KEY.body_hero_cape ?? null;
  }
  if (assetKey.startsWith("neck_")) {
    return ASSET_BY_KEY.neck_red_scarf ?? null;
  }
  if (assetKey.startsWith("face_")) {
    return ASSET_BY_KEY.face_coder_glasses ?? null;
  }
  if (assetKey.startsWith("shoes_")) {
    return ASSET_BY_KEY.shoes_1 ?? null;
  }
  if (assetKey.startsWith("hat_")) {
    return ASSET_BY_KEY.hat_starter_cap ?? null;
  }
  return null;
}

function Layer({ src, alt, className }: { src: string | null; alt: string; className?: string }) {
  if (!src) {
    return null;
  }
  return <img src={src} alt={alt} className={className ?? "absolute inset-0 h-full w-full object-cover"} />;
}

export default function ScratchAvatarPreview({ appearance }: Props) {
  const baseKey = appearance?.base_asset_key ?? "scratch_cat_body";
  return (
    <div className="relative mx-auto h-72 w-72 overflow-hidden rounded-3xl border-4 border-sky-200 bg-sky-50 shadow-inner">
      <Layer src={layerSrc(appearance?.background?.asset_key)} alt="Фон котика Scratch" />
      <Layer src={layerSrc(appearance?.home_decor?.asset_key)} alt="Предметы для дома" />
      <Layer src={layerSrc(baseKey)} alt="Котик Scratch" />
      <Layer src={layerSrc(appearance?.body_accessory?.asset_key)} alt="Аксессуар тела" />
      <Layer src={layerSrc(appearance?.neck_accessory?.asset_key)} alt="Аксессуар шеи" />
      <Layer src={layerSrc(appearance?.face_accessory?.asset_key)} alt="Аксессуар лица" />
      <Layer src={layerSrc(appearance?.shoes?.asset_key)} alt="Обувь котика" />
      <Layer src={layerSrc(appearance?.hat?.asset_key)} alt="Головной убор" />
    </div>
  );
}

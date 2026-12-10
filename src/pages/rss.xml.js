import rss from '@astrojs/rss';
import { getCollection } from 'astro:content';

export async function GET(context) {
  const posts = (await getCollection('blog')).sort(
    (a, b) => b.data.pubDate.valueOf() - a.data.pubDate.valueOf()
  );
  return rss({
    title: 'Radar Financeiro — Economia e Mercado',
    description: 'Notícias diárias sobre investimentos, loterias e economia no Brasil.',
    site: context.site,
    xmlns: { media: 'http://yahoo.com' },
    items: posts.slice(0, 20).map((post) => {
      const img = post.data.heroImage
        ? (post.data.heroImage.startsWith('http') ? post.data.heroImage : new URL(post.data.heroImage, context.site).toString())
        : '';
      return {
        title: post.data.title,
        pubDate: post.data.pubDate,
        description: post.data.description,
        link: `/blog/${post.id}/`,
        customData: img ? `<media:content url="${img}" medium="image" /><enclosure url="${img}" type="image/jpeg" length="10000" />` : '',
      };
    }),
  });
}
